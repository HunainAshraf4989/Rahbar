"""Bounded Gemini routing. Caller supplies a verified free-tier model allowlist."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from rahbar.config import COURSE_MODEL_LIMITS

logger = logging.getLogger(__name__)
PACIFIC = ZoneInfo("America/Los_Angeles")


def daily_quota(response: httpx.Response) -> bool:
    try:
        details = response.json()["error"]["details"]
        return any("perday" in violation.get("quotaId", "").lower()
                   for detail in details for violation in detail.get("violations", []))
    except (ValueError, KeyError, AttributeError, TypeError):
        return False


class QuotaExhausted(RuntimeError):
    pass


def generation_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Avoid Gemini's nested bounded-array state explosion; validate bounds locally."""
    result = deepcopy(schema)

    def visit(node: Any) -> None:
        if not isinstance(node, dict):
            return
        node.pop('maxItems', None)
        for key in ('properties', '$defs'):
            for child in node.get(key, {}).values():
                visit(child)
        for key in ('items', 'additionalProperties'):
            visit(node.get(key))
        for key in ('anyOf', 'oneOf', 'allOf', 'prefixItems'):
            for child in node.get(key, []):
                visit(child)

    visit(result)
    return result


@dataclass(frozen=True)
class ModelResponse:
    data: dict[str, Any]
    model: str
    attempted: tuple[str, ...]


class GeminiRouter:
    def __init__(self, client: httpx.AsyncClient, key: str, models: list[str]) -> None:
        if not models or len(set(models)) != len(models):
            raise ValueError('A nonempty unique free-tier model allowlist is required')
        import re
        if any(not re.fullmatch(r'[a-zA-Z0-9._-]+', model) for model in models):
            raise ValueError('Invalid model identifier')
        self.client, self.key, self.models = client, key, tuple(models)
        self.cooldown: dict[str, float] = {}
        self.lock = asyncio.Lock()
        self.minute: dict[str, deque[float]] = {model: deque() for model in models}
        self.day = datetime.now(PACIFIC).date()
        self.daily = dict.fromkeys(models, 0)
        self.limited: set[str] = set()

    def reserve(self, model: str) -> bool:
        today = datetime.now(PACIFIC).date()
        if today != self.day:
            self.day = today
            self.daily = dict.fromkeys(self.models, 0)
            self.limited.clear()
        now = time.monotonic()
        if model in self.limited or self.cooldown.get(model, 0) > now:
            return False
        if model in COURSE_MODEL_LIMITS:
            rpm, rpd = COURSE_MODEL_LIMITS[model]
            recent = self.minute[model]
            while recent and recent[0] <= now - 60:
                recent.popleft()
            if len(recent) >= rpm or self.daily[model] >= rpd:
                return False
            recent.append(now)
            self.daily[model] += 1
        return True

    async def generate(self, instruction: str, payload: dict[str, Any],
                       schema: dict[str, Any] | None, *, max_output_tokens: int = 2048,
                       max_attempts: int | None = None, timeout: float = 45) -> ModelResponse:
        if max_attempts is not None and max_attempts < 1:
            raise ValueError('Attempt limit must be positive')
        # Serialize quota accounting across concurrent turns/evaluation requests.
        async with self.lock:
            attempted: list[str] = []
            for model in self.models:
                if max_attempts is not None and len(attempted) >= max_attempts:
                    break
                if not self.reserve(model):
                    continue
                attempted.append(model)
                try:
                    response = await self.client.post(
                        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                        headers={'x-goog-api-key': self.key},
                        json={'systemInstruction': {'parts': [{'text': instruction}]},
                              'contents': [{'role': 'user', 'parts': [
                                  {'text': json.dumps(payload, ensure_ascii=False)}]}],
                              'generationConfig': {'temperature': 0, 'maxOutputTokens': max_output_tokens,
                                  'responseMimeType': 'application/json',
                                  # Leave output room for JSON instead of allowing dynamic
                                  # thinking to exhaust the shared output-token budget.
                                  **({'thinkingConfig': {'thinkingBudget': 512}}
                                     if model in {'gemini-2.5-flash', 'gemini-2.5-flash-lite'} else {}),
                                  **({'responseJsonSchema': generation_schema(schema)}
                                     if schema is not None else {})}}, timeout=timeout)
                except httpx.RequestError:
                    logger.warning('tutor_failure provider=gemini stage=answer model=%s status=transport', model)
                    self.cooldown[model] = time.monotonic() + 30
                    continue
                if response.is_error:
                    logger.warning('tutor_failure provider=gemini stage=answer model=%s status=%d',
                                   model, response.status_code)
                if response.status_code == 404:
                    self.cooldown[model] = float('inf')
                    continue
                if response.status_code == 429 and daily_quota(response):
                    self.limited.add(model)
                    continue
                if response.status_code in {429, 500, 502, 503, 504}:
                    delay = 60.
                    try:
                        delay = max(delay, float(response.headers.get('retry-after', '60')))
                    except ValueError:
                        pass
                    self.cooldown[model] = time.monotonic() + delay
                    continue
                if response.is_error:
                    # Never include response bodies, URLs with secrets, or headers in errors.
                    raise RuntimeError(f'Gemini request failed ({response.status_code})')
                try:
                    candidate = response.json()['candidates'][0]
                    if candidate['finishReason'] != 'STOP':
                        raise ValueError
                    raw = ''.join(p.get('text', '') for p in candidate['content']['parts']
                                  if not p.get('thought', False))
                    result = json.loads(raw)
                    if not isinstance(result, dict):
                        raise ValueError
                except (KeyError, IndexError, TypeError, ValueError):
                    raise RuntimeError('Invalid Gemini structured response') from None
                if model != self.models[0]:
                    logger.warning('tutor_fallback provider=gemini model=%s attempts=%d', model, len(attempted))
                return ModelResponse(result, model, tuple(attempted))
            if not attempted:
                logger.warning('tutor_failure provider=gemini stage=answer status=cooldown')
            raise QuotaExhausted('No configured model currently has available capacity')

    async def generate_once(self, instruction: str, payload: dict[str, Any],
                            schema: dict[str, Any]) -> ModelResponse:
        """One structured decision. Fail over to distinct models before any output is released."""
        return await self.generate(instruction, payload, schema, max_attempts=3, timeout=15)
