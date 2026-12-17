import asyncio

import httpx
import pytest
from rahbar.retrieval.gemini import GeminiRouter, QuotaExhausted


def test_quota_fallback_is_bounded_and_recorded():
    called = []
    def handle(request):
        called.append(request.url.path)
        if 'first:' in request.url.path:
            return httpx.Response(429, headers={'retry-after': '120'})
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP',
            'content': {'parts': [{'text': '{"ok":true}'}]}}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            router = GeminiRouter(client, 'test-secret', ['first', 'second'])
            result = await router.generate('instruction', {}, {})
            assert result.model == 'second'
            assert result.attempted == ('first', 'second')
            await router.generate('instruction', {}, {})
    asyncio.run(run())
    assert len(called) == 3


def test_all_exhausted_stops():
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(
                lambda r: httpx.Response(429))) as client:
            with pytest.raises(QuotaExhausted):
                await GeminiRouter(client, 'secret', ['a', 'b']).generate('', {}, {})
    asyncio.run(run())


def test_unavailable_model_falls_back_without_retry_loop():
    async def run():
        def handle(request):
            if 'retired:' in request.url.path:
                return httpx.Response(404)
            return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{}'}]}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            router=GeminiRouter(client,'secret',['retired','available'])
            assert (await router.generate('',{},{})).model=='available'
            assert (await router.generate('',{},{})).attempted==('available',)
    asyncio.run(run())


def test_json_mode_does_not_send_empty_schema():
    import json
    async def run():
        def handle(request):
            config = json.loads(request.content)['generationConfig']
            assert config['responseMimeType'] == 'application/json'
            assert 'responseJsonSchema' not in config
            return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP',
                'content': {'parts': [{'text': '{"statements":["A relay switches a circuit."]}'}]}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            result = await GeminiRouter(client, 'secret', ['available']).generate('', {}, None)
            assert result.data['statements']
    asyncio.run(run())


@pytest.mark.parametrize('model', ['gemini-2.5-flash', 'gemini-2.5-flash-lite', 'other-model'])
def test_flash_thinking_is_bounded_and_truncated_output_is_rejected(model):
    import json
    async def run():
        def handle(request):
            config = json.loads(request.content)['generationConfig']
            if model.startswith('gemini-2.5-flash'):
                assert config['thinkingConfig'] == {'thinkingBudget': 512}
            else:
                assert 'thinkingConfig' not in config
            return httpx.Response(200, json={'candidates': [{'finishReason': 'MAX_TOKENS',
                'content': {'parts': [{'text': '{"outcome":"answered"}'}]}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            with pytest.raises(RuntimeError, match='Invalid Gemini structured response'):
                await GeminiRouter(client, 'secret', [model]).generate('', {}, None)
    asyncio.run(run())


@pytest.mark.parametrize('status',[404,429,503])
def test_explicit_single_attempt_limit_is_respected(status):
    called = []
    def handle(request):
        called.append(request.url.path)
        return httpx.Response(status)
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            router = GeminiRouter(client,'secret',['first','second'])
            with pytest.raises(QuotaExhausted):
                await router.generate('instruction',{}, {}, max_attempts=1)
    asyncio.run(run())
    assert len(called) == 1


def test_answer_schema_keeps_bounds_locally_without_nested_provider_array_limits():
    import json

    from pydantic import ValidationError
    from rahbar.retrieval.orchestration import Decision

    schema = Decision.model_json_schema()
    async def run():
        def handle(request):
            wire = json.loads(request.content)['generationConfig']['responseJsonSchema']
            assert 'maxItems' not in wire['properties']['sentences']
            assert 'maxItems' not in wire['$defs']['Sentence']['properties']['citations']
            assert wire['$defs']['Sentence']['properties']['citations']['minItems'] == 1
            assert wire['additionalProperties'] is False
            return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP',
                'content': {'parts': [{'text': '{"outcome":"refused"}'}]}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            await GeminiRouter(client, 'secret', ['available']).generate_once('', {}, schema)
    asyncio.run(run())
    assert schema['properties']['sentences']['maxItems'] == 12
    with pytest.raises(ValidationError):
        Decision.model_validate({'outcome': 'retrieve', 'queries': ['q'] * 4, 'response_language': 'en'})


@pytest.mark.parametrize("status", [404, 429, 503])
def test_render_logs_distinguish_rejection_and_cooldown(status, caplog):
    async def run():
        def handle(request):
            return httpx.Response(status, text="private-body")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            router = GeminiRouter(client, "private-key", ["test-model"])
            for _ in range(2):
                with pytest.raises(QuotaExhausted):
                    await router.generate_once("private-instruction", {"text": "private-text"}, {})
    asyncio.run(run())
    assert f"provider=gemini stage=answer model=test-model status={status}" in caplog.text
    assert "provider=gemini stage=answer status=cooldown" in caplog.text
    assert "private-" not in caplog.text


@pytest.mark.parametrize("status", [404, 429, 500, 502, 503, 504])
def test_answer_fails_over_without_repeating_model(status):
    calls = []

    def handle(request):
        calls.append(request.url.path)
        if "first:" in request.url.path:
            return httpx.Response(status)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
            "content": {"parts": [{"text": "{}"}]}}]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            router = GeminiRouter(client, "test", ["first", "second"])
            response = await router.generate_once("question", {}, {})
            assert response.attempted == ("first", "second")
            assert (await router.generate_once("next", {}, {})).attempted == ("second",)
    asyncio.run(run())
    assert len(calls) == 3


def test_course_model_priority_and_usage_windows(monkeypatch):
    from datetime import timedelta

    from rahbar.config import COURSE_MODEL_LIMITS, RetrievalSettings

    first, second, third = RetrievalSettings("secret").models
    assert first == "gemini-3.5-flash-lite"
    monkeypatch.setitem(COURSE_MODEL_LIMITS, first, (1, 2))

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(
                200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "{}"}]}}]}))) as client:
            router = GeminiRouter(client, "fixture", [first, second, third])
            assert (await router.generate_once("", {}, {})).model == first
            assert (await router.generate_once("", {}, {})).model == second
            router.minute[first][0] -= 61
            assert (await router.generate_once("", {}, {})).model == first
            router.minute[first][0] -= 61
            assert (await router.generate_once("", {}, {})).model == second
            router.day -= timedelta(days=1)
            assert (await router.generate_once("", {}, {})).model == first
    asyncio.run(run())


def test_daily_limit_timeout_and_bounded_attempts():
    calls = []

    def handle(request):
        calls.append(request.url.path)
        if "first:" in request.url.path:
            return httpx.Response(429, json={"error": {"details": [
                {"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel"}]}]}})
        if "second:" in request.url.path:
            raise httpx.ReadTimeout("private")
        return httpx.Response(503)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            router = GeminiRouter(client, "fixture", ["first", "second", "third", "fourth"])
            with pytest.raises(QuotaExhausted):
                await router.generate_once("", {}, {})
            assert len(calls) == 3
            assert "first" in router.limited
            assert "second" in router.cooldown
            assert "third" in router.cooldown
    asyncio.run(run())
