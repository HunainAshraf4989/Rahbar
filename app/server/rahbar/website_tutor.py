"""Website composition for the course tutor; no answering logic lives here."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values

from rahbar.bootstrap import build_course_pipeline
from rahbar.config import Settings, load_qdrant_settings, load_retrieval_settings
from rahbar.contracts.models import PreparedLesson, TeachingContext
from rahbar.engine.lesson import relay_content
from rahbar.engine.pipeline import Pipeline
from rahbar.retrieval.gemini import GeminiRouter


def lesson_teaching(lesson: PreparedLesson) -> TeachingContext:
    return TeachingContext(course_id="relay-demo", content_version=lesson.content_version,
                           unit_id=lesson.unit_id, lesson_id=lesson.lesson_id, mode="tutor")


def course_enabled(root: Path) -> bool:
    values = {**dotenv_values(root / ".env"), **dotenv_values(root / ".env.local"), **os.environ}
    directory = str(values.get("RAHBAR_COURSE_INDEX_DIRECTORY") or "").strip()
    mode = values.get("RAHBAR_TUTOR_MODE") or ("course" if directory else "relay")
    if mode not in {"course", "relay"}:
        raise ValueError("RAHBAR_TUTOR_MODE must be course or relay")
    return mode == "course"


def load_course_index(root: Path) -> Any:
    settings = load_qdrant_settings(root)
    if not settings.url:
        raise ValueError("Course mode requires RAHBAR_QDRANT_URL or QDRANT_URL")

    from qdrant_client import QdrantClient

    from rahbar.retrieval.native_index import REVISION, NativeIndex, validate_collection

    client = QdrantClient(url=settings.url, api_key=settings.api_key or None, timeout=30)
    try:
        validate_collection(client)
        from sentence_transformers import SentenceTransformer

        encoder = SentenceTransformer("BAAI/bge-m3", revision=REVISION, device="cpu")
        encoder.max_seq_length = 1024
        return NativeIndex(client, encoder)
    except BaseException:
        client.close()
        raise


@asynccontextmanager
async def shared_index(root: Path) -> AsyncIterator[Any]:
    loading = asyncio.create_task(asyncio.to_thread(load_course_index, root))
    try:
        index = await asyncio.shield(loading)
    except asyncio.CancelledError:
        index = await loading
        await asyncio.to_thread(index.client.close)
        raise
    try:
        yield index
    finally:
        await asyncio.to_thread(index.client.close)


@asynccontextmanager
async def course_tutor(root: Path, content_root: Path,
                       settings: Settings, client: httpx.AsyncClient,
                       lesson: PreparedLesson) -> AsyncIterator[tuple[Pipeline, TeachingContext]]:
    async with shared_index(root) as index:
        retrieval = load_retrieval_settings(root)
        teaching = lesson_teaching(lesson)
        source = relay_content(content_root)
        pipeline = await asyncio.to_thread(build_course_pipeline, settings, client,
            router=GeminiRouter(client, retrieval.gemini_api_key, list(retrieval.models)),
            index=index, teaching=teaching, source_topics={entry.source.topic for entry in source.entries},
            source_hash=source.source_file_sha256, log_directory=root / ".cache/logs")
        try:
            yield pipeline, teaching
        finally:
            await pipeline.close()
