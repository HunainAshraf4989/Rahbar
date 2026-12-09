import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from rahbar import config
from rahbar.retrieval import evaluation, hybrid
from rahbar.retrieval.gemini import QuotaExhausted


@pytest.mark.parametrize('status', [503, 429])
def test_cli_retries_capacity_but_never_quota(tmp_path, monkeypatch, status):
    gold = tmp_path/'gold.jsonl'
    gold.write_text(json.dumps(dict(id='q', family_id='f', split='development',
        review_status='reviewed', review_reference='fixture', expected_outcome='answered',
        evidence_groups=[['p']]))+'\n')
    (tmp_path/'passages.jsonl').write_text('{}\n')
    monkeypatch.setattr(config, 'load_qdrant_settings', lambda *args: SimpleNamespace(url='', api_key=''))
    monkeypatch.setattr(config, 'load_retrieval_settings', lambda *args:
                        SimpleNamespace(models=('fixture',), gemini_api_key='fixture'))
    index = Mock()
    monkeypatch.setattr(hybrid, 'HybridIndex', lambda *args, **kwargs: index)
    actual_client = httpx.AsyncClient
    hooks = []
    def client(**kwargs):
        hooks.extend(kwargs['event_hooks']['response'])
        return actual_client(**kwargs)
    monkeypatch.setattr(httpx, 'AsyncClient', client)
    attempts = []
    async def run(*args, **kwargs):
        attempts.append(1)
        if len(attempts) < 3:
            response = httpx.Response(status, request=httpx.Request(
                'POST', 'https://example.invalid/models/fixture:generateContent'),
                json={'error': {'message': 'private provider detail', 'details': []}})
            for hook in hooks:
                await hook(response)
            raise QuotaExhausted('fixture')
    monkeypatch.setattr(evaluation, 'evaluate_retrieval', run)
    sleep = AsyncMock()
    monkeypatch.setattr('asyncio.sleep', sleep)
    script = Path(__file__).resolve().parents[4]/'tools/retrieval/evaluate.py'
    output = tmp_path/'run.jsonl'
    monkeypatch.setattr(sys, 'argv', [str(script), str(tmp_path), str(gold), str(output),
        '--revision', 'fixture', '--project-root', str(tmp_path), '--planned', '--free-tier-confirmed'])
    if status == 429:
        with pytest.raises(QuotaExhausted):
            runpy.run_path(str(script), run_name='__main__')
    else:
        runpy.run_path(str(script), run_name='__main__')
    assert len(attempts) == (3 if status == 503 else 1)
    assert sleep.await_count == (2 if status == 503 else 0)
    assert all(call.args == (60,) for call in sleep.await_args_list)
    index.client.close.assert_called_once()
    assert 'private provider detail' not in output.with_suffix('.provider-events.jsonl').read_text()
