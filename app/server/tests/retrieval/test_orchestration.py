import asyncio
import json
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from rahbar.contracts.ports import TurnContext
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.orchestration import AnswerValidationError


def passage(identifier='p', text='A relay is a switch.'):
    return dict(passage_id=identifier, canonical_text=text, review_status='draft',
                provenance=[dict(location='source:1', source_hash='hash')])


def answered(identifier='p', text='A relay is a switch.'):
    return dict(outcome='answered', response_language='en', sentences=[dict(text=text,
                citations=[dict(passage_id=identifier, quote=text)])])


class Router:
    def __init__(self, responses):
        self.responses, self.calls = iter(responses), []

    async def generate_once(self, instruction, payload, schema):
        self.calls.append((instruction, payload, schema))
        return SimpleNamespace(data={'response_language':'en', **next(self.responses)}, model='fixture')

    async def generate(self, *args, **kwargs):
        pytest.fail('Separate planner/judge or unrestricted model call')


def test_cache_answer_uses_one_call_and_no_full_search(tmp_path):
    router, full = Router([answered()]), Mock()
    service = AnswerService(router, full, cached_search=lambda q,k:[passage()], log_path=tmp_path/'trace')
    result = asyncio.run(service.answer('relay function?', []))
    assert result.outcome == 'answered' and result.evidence_ids == ['p']
    assert len(router.calls) == 1
    full.assert_not_called()
    rows = [json.loads(line) for line in (tmp_path/'trace').read_text().splitlines()]
    assert rows[-1]['event'] == 'request.completed'
    assert any(r.get('source') == 'lesson_cache' for r in rows)


def test_followup_uses_full_corpus_once_then_final_schema(tmp_path):
    router = Router([dict(outcome='retrieve', queries=['fuse function','fuse function']),
                     answered('new','A fuse protects a circuit.')])
    full = Mock(return_value=[passage('new','A fuse protects a circuit.')])
    service = AnswerService(router, full, cached_search=lambda q,k:[passage()], log_path=tmp_path/'trace')
    assert asyncio.run(service.answer('compare relay and fuse',[])).evidence_ids == ['new']
    full.assert_called_once_with('fuse function',10)
    assert len(router.calls) == 2
    final = router.calls[1]
    assert not final[1]['retrieval_allowed']
    assert final[1]['passages'][0]['id'] == 'new'
    assert {p['id'] for p in final[1]['passages']} == {'new','p'}
    assert 'retrieve' not in final[2]['properties']['outcome']['enum']


@pytest.mark.parametrize('cached', [[], [dict(passage(),provenance=[])]])
def test_empty_or_ineligible_cache_falls_back_before_model(cached):
    full = Mock(return_value=[passage()])
    router = Router([answered()])
    result = asyncio.run(AnswerService(router,full,cached_search=lambda q,k:cached).answer('question',[]))
    assert result.outcome == 'answered' and len(router.calls) == 1
    assert router.calls[0][1]['evidence_scope'] == 'full_corpus'
    full.assert_called_once_with('question',10)


@pytest.mark.parametrize('decision', [dict(outcome='social',message='Hello!'),
    dict(outcome='clarification',message='Which component?'), dict(outcome='refused')])
def test_terminal_decisions_need_no_extra_model_call(decision):
    router = Router([decision])
    result = asyncio.run(AnswerService(router,lambda q,k:[]).answer('question',[]))
    assert result.outcome == decision['outcome'] and len(router.calls) == 1
    assert not result.sentences and not result.evidence_ids


def test_history_and_pending_clarification_reach_answering_call_as_data():
    history = [{'question':'How does it work?', 'answer':'Do you mean the relay or fuse?'}]
    router = Router([dict(outcome='retrieve',queries=['relay operation']), answered()])
    asyncio.run(AnswerService(router,lambda q,k:[passage()]).answer(
        'the relay',history,pending_question='How does it work?'))
    assert all(call[1]['history'] == history for call in router.calls)
    assert all(call[1]['question'] == 'the relay' for call in router.calls)
    assert all(call[1]['pending_question'] == 'How does it work?' for call in router.calls)


def test_second_search_request_is_a_failure_without_third_model_call():
    router = Router([dict(outcome='retrieve',queries=['a']),dict(outcome='retrieve',queries=['b'])])
    full = Mock(return_value=[])
    with pytest.raises(ValidationError):
        asyncio.run(AnswerService(router,full,cached_search=lambda q,k:[passage()]).answer('q',[]))
    assert len(router.calls) == 2 and full.call_count == 1


@pytest.mark.parametrize('decision', [
    dict(outcome='retrieve',queries=['a'],message='premature answer'),
    dict(outcome='answered',sentences=answered()['sentences'],queries=['a']),
    dict(outcome='shell',queries=['delete data']),
    dict(outcome='retrieve',queries=['a','b','c','d']),
    dict(outcome='retrieve',queries=[' ']),
    dict(outcome='social',message='hello',course_id='foreign'),
    dict(outcome='answered',sentences=[]),
])
def test_invalid_or_mixed_actions_fail_without_repair(decision):
    router = Router([decision])
    with pytest.raises(ValidationError):
        asyncio.run(AnswerService(router,lambda q,k:[]).answer('q',[]))
    assert len(router.calls) == 1


def test_fake_citation_is_failure_not_content_refusal():
    router = Router([answered('fake')])
    with pytest.raises(AnswerValidationError, match='invalid_citation'):
        asyncio.run(AnswerService(router,lambda q,k:[passage()]).answer('q',[]))
    assert len(router.calls) == 1


def test_cancellation_during_retrieval_stops_before_model(tmp_path):
    entered, release = threading.Event(), threading.Event()
    def search(q,k):
        entered.set()
        assert release.wait(2)
        return [passage()]
    async def run():
        ctx = TurnContext('s','t',0,'e',asyncio.Event())
        router = Router([answered()])
        task = asyncio.create_task(AnswerService(router,search,log_path=tmp_path/'trace').answer('q',[],context=ctx))
        try:
            assert await asyncio.to_thread(entered.wait,1)
            ctx.cancelled.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task,.5)
            assert not router.calls
        finally:
            release.set()
    asyncio.run(run())
    assert json.loads((tmp_path/'trace').read_text().splitlines()[-1])['event'] == 'request.cancelled'


def test_failed_model_attempt_is_counted_before_failure(tmp_path):
    class FailingRouter:
        async def generate_once(self,*args):
            raise RuntimeError('private provider payload')
    path = tmp_path/'trace'
    with pytest.raises(RuntimeError):
        asyncio.run(AnswerService(FailingRouter(),lambda q,k:[],log_path=path).answer('q',[]))
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    requests = [row for row in rows if row['event'] == 'model.request']
    assert len(requests) == 1 and requests[0]['answering_call'] == 1
    assert rows[-1]['event'] == 'request.failed'
    assert 'private provider payload' not in path.read_text()
