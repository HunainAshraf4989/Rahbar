"""Composition root: change adapters here, not in the orchestration flow."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx

from rahbar.config import Settings
from rahbar.contracts.models import Passage, TeachingContext
from rahbar.engine.dummy import (
    BasicNormalizer,
    DeterministicGeneration,
    DummyChecker,
    DummyRetrieval,
)
from rahbar.engine.pipeline import Pipeline
from rahbar.providers.elevenlabs import ElevenLabs
from rahbar.providers.gemini import GeminiGeneration
from rahbar.retrieval.relay import LocalRelayRetrieval, RelayChecker, RelayNormalizer

if TYPE_CHECKING:
    from rahbar.engine.course_pipeline import CoursePipeline
    from rahbar.retrieval.answer import AnswerService
    from rahbar.retrieval.gemini import GeminiRouter


def build_pipeline(settings: Settings, client: httpx.AsyncClient,
                   passages: list[Passage] | None = None) -> tuple[Pipeline, TeachingContext]:
    speech = ElevenLabs(settings, client)
    if settings.answer_mode == "gemini":
        return (Pipeline(speech, LocalRelayRetrieval(passages), GeminiGeneration(settings, client),
                         RelayChecker(passages), RelayNormalizer(passages), speech),
                TeachingContext(course_id="relay-demo", content_version="relay-demo-v1",
                                unit_id="relay", lesson_id="relay-demo", mode="tutor"))
    return (Pipeline(speech, DummyRetrieval(), DeterministicGeneration(), DummyChecker(),
                     BasicNormalizer(), speech),
            TeachingContext(course_id="dummy", content_version="dummy-v1", unit_id="dummy",
                            lesson_id="dummy", mode="tutor"))


def build_course_answers(router: "GeminiRouter", index: Any, log_directory: Path) -> "AnswerService":
    """Share the full course index and router, keeping lesson caches per pipeline."""
    from rahbar.retrieval.answer import AnswerService

    return AnswerService(router, lambda q, k: index.search(q, k),
        index_version=index.collection, log_path=log_directory / 'retrieval.jsonl')


def build_course_pipeline(settings: Settings, client: httpx.AsyncClient, *,
                          router: "GeminiRouter", index: Any, teaching: TeachingContext,
                          source_topics: set[str], source_hash: str,
                          log_directory: Path = Path('.cache/logs')) -> "CoursePipeline":
    """Compose Python voice answering and automatic source-cache management.

    The caller supplies the selected lesson's provenance, signals enter/leave,
    and awaits pipeline.close() before closing the shared HTTP/index clients.
    """
    from rahbar.engine.course_pipeline import CoursePipeline
    from rahbar.retrieval.cache_lifecycle import LessonCacheLifecycle, source_units
    from rahbar.retrieval.native_index import NativeIndex

    units = (index.lesson_units(source_topics, source_hash) if isinstance(index, NativeIndex)
             else source_units(index.records, source_topics, source_hash))
    cache = LessonCacheLifecycle(index, units,
        lesson_id=teaching.lesson_id, content_version=teaching.content_version,
        log_path=log_directory / 'retrieval.jsonl')
    answers = build_course_answers(router, index, log_directory)
    speech = ElevenLabs(settings, client)
    return CoursePipeline(speech, answers, speech, lesson_id=teaching.lesson_id,
        content_version=teaching.content_version, cache=cache,
        log_path=log_directory / 'pipeline.jsonl')
