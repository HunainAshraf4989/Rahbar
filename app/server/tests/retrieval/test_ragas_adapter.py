import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('ragas')


def test_ragas_faithfulness_adapter_and_checkpoint(tmp_path):
    path = Path(__file__).resolve().parents[4] / 'tools/retrieval/ragas_eval.py'
    spec = importlib.util.spec_from_file_location('rahbar_ragas_eval', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    class Router:
        models = ('fixture',)
        def __init__(self):
            self.calls = 0
        async def generate(self, instruction, payload, schema, **kwargs):
            self.calls += 1
            data = ({'statements': ['A relay is a switch.']} if self.calls == 1 else
                    {'statements': [{'statement': 'A relay is a switch.',
                                     'reason': 'Explicitly stated.', 'verdict': 1}]})
            return SimpleNamespace(data=data, model='fixture')
    async def run():
        router = Router()
        judge = module.Judge(router, tmp_path)
        metric = module.Faithfulness(llm=judge)
        sample = module.SingleTurnSample(user_input='What is a relay?',
            response='A relay is a switch.', retrieved_contexts=['A relay is a switch.'])
        assert await metric.single_turn_ascore(sample) == 1.
        assert await metric.single_turn_ascore(sample) == 1.
        assert router.calls == 2
        assert judge.used_models == ['fixture'] * 4
    asyncio.run(run())


def test_ragas_preserves_refusals_without_answer_metrics(tmp_path, monkeypatch):
    import json
    path = Path(__file__).resolve().parents[4] / 'tools/retrieval/ragas_eval.py'
    spec = importlib.util.spec_from_file_location('rahbar_ragas_outcomes', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'load_retrieval_settings', lambda root: SimpleNamespace(
        gemini_api_key='fixture', judge_models=('fixture',)))
    monkeypatch.setattr(module, 'LocalEmbeddings', lambda: None)
    class Metric:
        async def single_turn_ascore(self, sample):
            raise AssertionError('Refusals must not invoke answer metrics')
    for name in ['Faithfulness', 'LLMContextPrecisionWithReference',
                 'LLMContextRecall', 'ResponseRelevancy']:
        monkeypatch.setattr(module, name, lambda **kwargs: Metric())
    source = tmp_path / 'answers.jsonl'
    source.write_text(json.dumps(dict(id='1', language='en', review_status='reviewed',
        reviewers=['fixture-reviewer'], actual_outcome='refused', expected_outcome='refused'))+'\n')
    output = tmp_path / 'scores.jsonl'
    args = SimpleNamespace(project_root=tmp_path, answers=source, output=output)
    asyncio.run(module.main(args))
    asyncio.run(module.main(args))
    result = json.loads(output.read_text())
    assert result['status'] == 'requires_outcome_review'
    assert result['scores'] == {}
