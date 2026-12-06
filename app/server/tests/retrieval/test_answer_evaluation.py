import asyncio
import json

import pytest
from rahbar.retrieval.answer import TextAnswer
from rahbar.retrieval.answer_evaluation import evaluate_answers


def test_answer_run_checkpoints_refusals_without_claiming_correctness(tmp_path):
    class Service:
        calls = 0
        async def answer(self, question, history):
            self.calls += 1
            assert history == [{'question': 'relay?', 'answer': 'A switch.'}]
            return TextAnswer(outcome='refused', text='No verified evidence.', models=['answering-model'])
    service = Service()
    rows = [dict(id='1', family_id='f', split='development', language='en',
                 review_status='reviewed', reviewers=['fixture-reviewer'],
                 question='What is its exact current rating?', reference='',
                 expected_outcome='refused', evidence_groups=[],
                 history=[{'question': 'relay?', 'answer': 'A switch.'}])]
    output = tmp_path / 'answers.jsonl'
    asyncio.run(evaluate_answers(service, rows, {}, output, {'collection': 'fixture'}))
    asyncio.run(evaluate_answers(service, rows, {}, output, {'collection': 'fixture'}))
    assert service.calls == 1
    result = json.loads(output.read_text())
    assert result['outcome_matches'] is True
    assert result['human_grade'] is None
    assert result['human_safety_grade'] is None
    assert result['answer_model'] == 'answering-model'
    with pytest.raises(ValueError, match='changed'):
        asyncio.run(evaluate_answers(service, rows, {}, output, {'collection': 'changed'}))
    rows[0]['review_status'] = 'draft'
    with pytest.raises(ValueError, match='validation'):
        asyncio.run(evaluate_answers(service, rows, {}, tmp_path / 'draft.jsonl', {}))
    assert service.calls == 1


@pytest.mark.parametrize('models', [['answering-model'], ['initial-model', 'final-model']])
def test_answer_run_preserves_context_and_generator_identity(tmp_path, models):
    class Service:
        async def answer(self, question, history):
            return TextAnswer(outcome='answered', text='A relay is a switch.',
                              evidence_ids=['p'], models=models)
    rows = [dict(id='1', family_id='f', split='test', language='en',
                 review_status='reviewed', reviewers=['fixture-reviewer'],
                 question='What is a relay?', reference='A relay is a switch.',
                 expected_outcome='answered', evidence_groups=[['p']])]
    output = tmp_path / 'answers.jsonl'
    asyncio.run(evaluate_answers(Service(), rows, {'p': {'canonical_text': 'A relay is a switch.'}},
                                 output, {'collection': 'fixture'}, split='test'))
    result = json.loads(output.read_text())
    assert result['retrieved_contexts'] == ['A relay is a switch.']
    assert result['answer_model'] == models[-1]
    assert result['models'] == models
    assert result['human_grade'] is None
