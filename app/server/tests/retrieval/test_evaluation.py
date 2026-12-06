import pytest
from rahbar.retrieval.evaluation import score, validate_gold


def test_cross_topic_requires_both_facts():
    assert score(['a', 'alias-a'], [['a', 'alias-a'], ['b']])['recall'] == .5
    assert score(['a', 'alias-a'], [['a', 'alias-a'], ['b']])['complete_evidence'] == 0
    assert score(['a', 'b'], [['a', 'alias-a'], ['b']])['complete_evidence'] == 1


def test_reject_unreviewed_and_leaking_gold():
    row = dict(id='1', family_id='x', split='development', review_status='draft',
               reviewers=[], expected_outcome='answered', evidence_groups=[['a']])
    with pytest.raises(ValueError, match='validation'):
        validate_gold([row])
    row.update(review_status='reviewed', reviewers=['reviewer'])
    with pytest.raises(ValueError, match='leaks'):
        validate_gold([row, dict(row, id='2', split='test')])


def test_binary_ndcg_and_missing_evidence():
    assert score(['irrelevant', 'a'], [['a']])['ndcg'] == pytest.approx(1 / 1.584962500721156)
    assert score([], [['a']]) == dict(recall=0., complete_evidence=0., mrr=0., ndcg=0.)


def test_recorded_reference_validation_is_accepted():
    row = dict(id='q', family_id='f', split='development', review_status='reviewed',
               review_reference='batch-000:reference-validation', expected_outcome='answered',
               evidence_groups=[['source']])
    validate_gold([row])
    row['review_reference'] = ''
    with pytest.raises(ValueError, match='recorded'):
        validate_gold([row])


def test_plans_survive_retrieval_failure_and_completed_queries_are_not_repeated(tmp_path):
    import asyncio
    import json
    from types import SimpleNamespace

    from rahbar.retrieval.evaluation import evaluate_retrieval

    rows = [dict(id='q', family_id='f', split='development', language='en',
        question='What does it do?', history=[{'question': 'relay', 'answer': 'A component.'}],
        review_status='reviewed', review_reference='fixture', expected_outcome='answered',
        evidence_groups=[['p']])]
    class Planner:
        calls = 0
        async def plan(self, question, history):
            self.calls += 1
            assert history == rows[0]['history']
            return SimpleNamespace(uses_history=True, standalone='relay purpose', subquestions=[], clarification=None), 'fixture'
    class Index:
        collection = 'fixture'
        failing = True
        calls = 0
        def search(self, query, k, mode):
            self.calls += 1
            if self.failing:
                raise TimeoutError('remote failure')
            return [{'passage_id': 'p'}]
    planner, index = Planner(), Index()
    output = tmp_path/'run.jsonl'
    config = dict(mode='hybrid', embedding_revision='fixture')
    with pytest.raises(TimeoutError):
        asyncio.run(evaluate_retrieval(index, rows, output, config, planner=planner))
    assert planner.calls == 1
    index.failing = False
    asyncio.run(evaluate_retrieval(index, rows, output, config, planner=planner))
    calls = index.calls
    asyncio.run(evaluate_retrieval(index, rows, output, config, planner=planner))
    assert planner.calls == 1 and index.calls == calls
    result = json.loads(output.read_text())
    assert result['plan_reused'] and result['at_10']['complete_evidence'] == 1
    assert result['latency_scope'] == 'retrieval_only_cached_plan'
    with pytest.raises(ValueError, match='input/config changed'):
        asyncio.run(evaluate_retrieval(index, rows, output, dict(config, mode='dense'), planner=planner))
    with pytest.raises(ValueError, match='input/config changed'):
        asyncio.run(evaluate_retrieval(index, [dict(rows[0], question='changed')], output, config, planner=planner))


def test_clarification_does_not_retrieve_and_orphaned_output_is_rejected(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    from rahbar.retrieval.evaluation import evaluate_retrieval

    rows = [dict(id='q', family_id='f', split='development', language='en', question='it?',
        review_status='reviewed', review_reference='fixture', expected_outcome='clarification',
        evidence_groups=[])]
    index = Mock(collection='fixture')
    planner = SimpleNamespace(plan=AsyncMock(return_value=(
        SimpleNamespace(standalone='it?', subquestions=[], clarification='which?'), 'fixture')))
    config = dict(mode='hybrid', embedding_revision='fixture')
    output = tmp_path/'run.jsonl'
    asyncio.run(evaluate_retrieval(index, rows, output, config, planner=planner))
    index.search.assert_not_called()
    other = tmp_path/'orphan.jsonl'
    other.write_text('')
    with pytest.raises(ValueError, match='without a run manifest'):
        asyncio.run(evaluate_retrieval(index, rows, other, config, planner=planner))


def test_invalid_plan_is_counted_and_not_retried_until_it_passes(tmp_path):
    import asyncio
    import json
    from unittest.mock import AsyncMock, Mock

    from rahbar.retrieval.evaluation import evaluate_retrieval
    rows = [dict(id=str(i), family_id=str(i), split='development', language='en',
        question='question', review_status='reviewed', review_reference='fixture',
        expected_outcome='answered', evidence_groups=[['p']]) for i in range(2)]
    planner = Mock(plan=AsyncMock(side_effect=ValueError('private provider payload')))
    index = Mock(collection='fixture')
    output = tmp_path/'run.jsonl'
    config = dict(mode='hybrid', embedding_revision='fixture')
    asyncio.run(evaluate_retrieval(index, rows, output, config, planner=planner))
    asyncio.run(evaluate_retrieval(index, rows, output, config, planner=planner))
    assert planner.plan.await_count == 2
    index.search.assert_not_called()
    saved = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(saved) == 2
    assert all(r['planning_error'] == 'invalid_plan' and r['at_10']['complete_evidence'] == 0 for r in saved)
    assert 'private provider payload' not in output.read_text()
