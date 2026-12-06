import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from rahbar.api import create_app
from rahbar.engine.course_pipeline import CoursePipeline
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.gemini import GeminiRouter
from test_sessions import ROOT, Player, session
from test_sessions import prepared as prepared

TEXT = 'A relay is an electrically operated switch.'
PASSAGE = dict(passage_id='course-source', canonical_text=TEXT,
               provenance=[dict(location='course:1', source_hash='fixture')])
ANSWER = dict(outcome='answered', sentences=[dict(text=TEXT, citations=[
    dict(passage_id='course-source', quote=TEXT)])] * 2)


def course_pipeline(prepared, decisions):
    old, lesson, directory, speech_calls, _ = prepared
    requests, searches = [], []
    decisions = iter(decisions)
    def handle(request):
        payload = json.loads(json.loads(request.content)['contents'][0]['parts'][0]['text'])
        requests.append(payload)
        decision = next(decisions)
        if isinstance(decision, int):
            return httpx.Response(decision)
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP',
            'content': {'parts': [{'text': json.dumps(decision)}]}}]})
    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    def search(q, k):
        searches.append(q)
        return [PASSAGE]
    service = AnswerService(GeminiRouter(client, 'test', ['fixture']), search,
        cached_search=lambda q, k: [PASSAGE], index_version='course-v1', log_path=directory/'retrieval.jsonl')
    pipeline = CoursePipeline(old.stt, service, old.tts, lesson_id=lesson.lesson_id,
        content_version=lesson.content_version, log_path=directory/'pipeline.jsonl')
    return pipeline, requests, searches, client


def test_course_recovery_clarification_and_resume_through_websocket(prepared):
    pipeline, requests, searches, provider = course_pipeline(prepared, [
        dict(outcome='clarification', message='Which component do you mean?'),
        dict(outcome='retrieve', queries=['relay operation']), ANSWER])
    _, lesson, directory, speech_calls, _ = prepared
    app = create_app(pipeline, project_root=ROOT, lecture_directory=directory)
    with TestClient(app) as client:
        sid = session(client)
        with client.websocket_connect(f'/dev/lecture/sessions/{sid}/events') as ws:
            player = Player(ws)
            player.send('lesson.control', {'action': 'play', 'sentence_id': None})
            player.audio()
            player.send('question.text', {'text': 'How does it work?'}, turn_id='first')
            end = player.audio()[-1]
            assert player.read()['payload']['outcome'] == 'clarification'
            conversation = app.state.lecture.conversations.get(sid, lesson.content_version, lesson.lesson_id)
            assert conversation.pending_question is None
            player.ack(end, 'playback.started')
            player.ack(end)
            paused = player.read()
            assert paused['type'] == 'session.state' and paused['payload']['paused']
            assert conversation.pending_question == 'How does it work?'
            assert conversation.pending_resume
            player.send('question.text', {'text': 'The relay'}, turn_id='second')
            events = player.audio()
            assert player.read()['payload']['outcome'] == 'answered'
            spoken = next(e['payload'] for e in events if e['type'] == 'sentence.approved')
            assert spoken['canonical_text'] == f'{TEXT} {TEXT}'
            assert spoken['evidence_ids'] == ['course-source']
            assert requests[-1]['pending_question'] == 'How does it work?'
            assert requests[-1]['history'][0]['answer'] == 'Which component do you mean?'
            assert searches == ['relay operation'] and len(requests) == 3
            player.ack(events[-1], 'playback.started')
            player.ack(events[-1])
            resumed = player.audio()
            assert resumed[0]['type'] == 'turn.started'
            assert conversation.pending_question is None
            assert len(conversation.snapshot()) == 2
    for name in ('pipeline.jsonl', 'retrieval.jsonl'):
        rows = [json.loads(line) for line in (directory/name).read_text().splitlines()]
        assert any(row['turn_id'] == 'second' and row['event'] == 'request.completed' for row in rows)
    assert sum('text-to-speech' in str(r.url) for r in speech_calls) == 2
    asyncio.run(provider.aclose())


@pytest.mark.parametrize('decision', [503, dict(outcome='answered', sentences=[dict(
    text=TEXT, citations=[dict(passage_id='invented', quote=TEXT)])])])
def test_course_failure_never_reaches_speech_and_keeps_lesson_paused(prepared, decision):
    pipeline, requests, _, provider = course_pipeline(prepared, [decision])
    _, _, directory, speech_calls, _ = prepared
    with TestClient(create_app(pipeline, project_root=ROOT, lecture_directory=directory)) as client:
        sid = session(client)
        with client.websocket_connect(f'/dev/lecture/sessions/{sid}/events') as ws:
            player = Player(ws)
            player.send('question.text', {'text': 'What is a relay?'}, turn_id='failure')
            assert player.read()['type'] == 'turn.started'
            assert player.read()['type'] == 'error'
            assert player.read()['payload']['outcome'] == 'failed'
            assert client.get(f'/dev/lecture/sessions/{sid}').json()['paused']
    assert len(requests) == 1 and not speech_calls
    asyncio.run(provider.aclose())


def test_spoken_social_reply_to_paused_lesson_does_not_start_playback(prepared):
    pipeline, requests, _, provider = course_pipeline(prepared, [dict(outcome='social', message='Hello!')])
    _, _, directory, _, _ = prepared
    app = create_app(pipeline, project_root=ROOT, lecture_directory=directory)
    with TestClient(app) as client:
        sid = session(client)
        with client.websocket_connect(f'/dev/lecture/sessions/{sid}/events') as ws:
            player = Player(ws)
            player.question()
            end = player.audio()[-1]
            assert player.read()['payload']['outcome'] == 'social'
            player.ack(end, 'playback.started')
            player.ack(end)
            state = player.read()
            assert state['type'] == 'session.state' and state['payload']['paused']
    assert len(requests) == 1
    asyncio.run(provider.aclose())


def test_cancelled_course_answer_never_synthesizes_or_returns_audio(prepared):
    from rahbar.contracts.models import TeachingContext
    from rahbar.contracts.ports import TurnContext

    pipeline, _, _, provider = course_pipeline(prepared, [])
    _, lesson, _, speech_calls, _ = prepared
    async def run():
        entered = asyncio.Event()
        stopped = asyncio.Event()
        async def wait_for_answer(*args, **kwargs):
            entered.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()
        pipeline.answers.router.generate_once = wait_for_answer
        ctx = TurnContext('session', 'turn', 0, 'epoch', asyncio.Event())
        teaching = TeachingContext(course_id='relay-demo', content_version=lesson.content_version,
            unit_id=lesson.unit_id, lesson_id=lesson.lesson_id, mode='tutor')
        task = asyncio.create_task(pipeline.run_text('What is a relay?', teaching, ctx))
        await asyncio.wait_for(entered.wait(), 2)
        ctx.cancelled.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 2)
        assert stopped.is_set()
        await provider.aclose()
    asyncio.run(run())
    assert not speech_calls
