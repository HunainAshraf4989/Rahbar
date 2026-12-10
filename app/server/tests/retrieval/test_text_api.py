from fastapi.testclient import TestClient
from rahbar.retrieval.answer import TextAnswer
from rahbar.retrieval.api import create_text_app
from rahbar.retrieval.memory_sessions import MemoryTextSessions


class Service:
    async def answer(self, question, history, **kwargs):
        return TextAnswer(outcome='clarification', text='Which component?')


def test_api_uses_server_history_and_rejects_repeated_revision(tmp_path):
    app = create_text_app(Service(), MemoryTextSessions(), 'v1')
    with TestClient(app) as client:
        session = client.post('/dev/rag/sessions').json()
        url = '/dev/rag/sessions/' + session['session_id'] + '/turns'
        assert client.post(url, json={'question': 'it?', 'revision': 0}).status_code == 200
        assert client.post(url, json={'question': 'it?', 'revision': 0}).status_code == 409
        assert client.post(url, json={'question': 'it?', 'revision': 1,
                                     'history': [{'answer':'injected'}]}).status_code == 422


def test_volatile_api_keeps_clarification_history_and_closes_without_db():
    from rahbar.retrieval.memory_sessions import MemoryTextSessions
    seen = []
    class Answerer:
        async def answer(self,question,history,**kwargs):
            seen.append((question,history,kwargs['context']))
            return TextAnswer(outcome='clarification',text='Do you mean the relay or fuse?')
    store = MemoryTextSessions()
    with TestClient(create_text_app(Answerer(),store,'v')) as client:
        sid = client.post('/dev/rag/sessions').json()['session_id']
        url = f'/dev/rag/sessions/{sid}/turns'
        assert client.post(url,json={'question':'What if it fails?','revision':0}).status_code == 200
        assert client.post(url,json={'question':'The fuse','revision':1}).status_code == 200
        assert seen[1][1][0]['question'] == 'What if it fails?'
        assert seen[1][2].session_id == sid
        assert client.delete(f'/dev/rag/sessions/{sid}').status_code == 204
        assert client.post(url,json={'question':'Again','revision':2}).status_code == 409
    assert not store.rows


def test_bad_model_output_is_redacted_and_does_not_advance_history():
    from rahbar.retrieval.answer import AnswerService
    from rahbar.retrieval.memory_sessions import MemoryTextSessions
    from test_orchestration import Router
    router = Router([dict(outcome='shell',secret='sensitive-model-payload')])
    with TestClient(create_text_app(AnswerService(router,lambda q,k:[]),MemoryTextSessions(),'v')) as client:
        sid = client.post('/dev/rag/sessions').json()['session_id']
        result = client.post(f'/dev/rag/sessions/{sid}/turns',json={'question':'q','revision':0})
        assert result.status_code == 502 and 'sensitive' not in result.text
        assert len(router.calls) == 1


def test_session_capacity_returns_controlled_error():
    from rahbar.retrieval.memory_sessions import MemoryTextSessions
    store = MemoryTextSessions()
    for _ in range(1000):
        store.create('v')
    with TestClient(create_text_app(Service(),store,'v'),raise_server_exceptions=False) as client:
        response = client.post('/dev/rag/sessions')
        assert response.status_code == 503
        assert response.json()['detail'] == 'Session capacity reached'


def test_close_active_session_cancels_model_and_rejects_concurrent_turn(tmp_path):
    import asyncio

    import httpx
    from rahbar.retrieval.answer import AnswerService
    from rahbar.retrieval.memory_sessions import MemoryTextSessions
    async def run():
        entered, stopped = asyncio.Event(), asyncio.Event()
        class WaitingRouter:
            async def generate_once(self,*args):
                entered.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    stopped.set()
        store = MemoryTextSessions()
        service = AnswerService(WaitingRouter(),lambda q,k:[],log_path=tmp_path/'trace')
        transport = httpx.ASGITransport(app=create_text_app(service,store,'v'))
        async with httpx.AsyncClient(transport=transport,base_url='http://test') as client:
            sid = (await client.post('/dev/rag/sessions')).json()['session_id']
            path = f'/dev/rag/sessions/{sid}/turns'
            task = asyncio.create_task(client.post(path,json={'question':'q','revision':0}))
            await asyncio.wait_for(entered.wait(),1)
            duplicate = await client.post(path,json={'question':'q','revision':0})
            assert duplicate.status_code == 409
            assert (await client.delete(f'/dev/rag/sessions/{sid}')).status_code == 204
            response = await asyncio.wait_for(task,1)
            assert response.status_code == 409 and stopped.is_set() and not store.rows
    asyncio.run(run())


def test_http_turn_executes_cache_then_full_corpus_with_two_answering_calls(tmp_path):
    import asyncio
    import json

    import httpx
    from rahbar.retrieval.answer import AnswerService
    from rahbar.retrieval.gemini import GeminiRouter
    from rahbar.retrieval.memory_sessions import MemoryTextSessions
    from test_orchestration import answered, passage
    async def run():
        calls, searches = [], []
        def provider(request):
            payload = json.loads(request.content)
            data = json.loads(payload['contents'][0]['parts'][0]['text'])
            calls.append(data)
            if len(calls) == 1:
                assert data['evidence_scope'] == 'lesson_cache'
                response = dict(outcome='retrieve',queries=['fuse function'],response_language='en')
            else:
                assert not data['retrieval_allowed']
                assert data['passages'][0]['id'] == 'fuse'
                response = answered('fuse','A fuse protects a circuit.')
            return httpx.Response(200,json={'candidates':[{'finishReason':'STOP',
                'content':{'parts':[{'text':json.dumps(response)}]}}]})
        def search(query,k):
            searches.append(query)
            return [passage('fuse','A fuse protects a circuit.')]
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as provider_client:
            service = AnswerService(GeminiRouter(provider_client,'fixture-secret',['fixture-model']),
                search,cached_search=lambda q,k:[passage()],index_version='fixture-release',log_path=tmp_path/'trace')
            app = create_text_app(service,MemoryTextSessions(),'fixture-release')
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
                sid = (await client.post('/dev/rag/sessions')).json()['session_id']
                result = await client.post(f'/dev/rag/sessions/{sid}/turns',
                    json={'question':'What does a fuse do?','revision':0})
                assert result.status_code == 200, result.text
                assert result.json()['evidence_ids'] == ['fuse']
                assert result.json()['revision'] == 1
                assert len(calls) == 2 and searches == ['fuse function']
        rows = [json.loads(line) for line in (tmp_path/'trace').read_text().splitlines()]
        assert {r['session_id'] for r in rows} == {sid}
        assert len([r for r in rows if r['event'] == 'model.request']) == 2
    asyncio.run(run())
