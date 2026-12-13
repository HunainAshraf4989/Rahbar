"""Website composition for the course tutor; no answering logic lives here."""

import asyncio
import hashlib
import json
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


def course_directory(root: Path) -> Path | None:
    values = {**dotenv_values(root / ".env"), **dotenv_values(root / ".env.local"), **os.environ}
    directory = str(values.get("RAHBAR_COURSE_INDEX_DIRECTORY") or "").strip()
    mode = values.get("RAHBAR_TUTOR_MODE") or ("course" if directory else "relay")
    if mode not in {"course", "relay"}:
        raise ValueError("RAHBAR_TUTOR_MODE must be course or relay")
    if mode == "relay":
        return None
    if not directory:
        raise ValueError("Course tutor requires RAHBAR_COURSE_INDEX_DIRECTORY")
    return root / directory


def load_course_index(directory: Path, root: Path) -> Any:
    manifest = json.loads((directory / "index.json").read_text(encoding="utf-8"))
    validation = json.loads((directory / "validation.json").read_text(encoding="utf-8"))
    fingerprint = hashlib.sha256((directory / "passages.jsonl").read_bytes()).hexdigest()
    revision = manifest.get("revision")
    if (not isinstance(revision, str) or not revision
            or manifest.get("model") != "BAAI/bge-m3"
            or validation.get("status") != "passed"
            or validation.get("embedding_revision") != revision
            or validation.get("passages_sha256") != fingerprint):
        raise ValueError("Course index manifest or corpus validation does not match")
    # Import optional embedding dependencies only after checking the local release.
    from rahbar.retrieval.hybrid import HybridIndex

    qdrant = load_qdrant_settings(root)
    index = HybridIndex(directory, revision, qdrant.url or None, api_key=qdrant.api_key or None)
    try:
        if (index.collection != manifest.get("collection")
                or len(index.records) != manifest.get("count")
                or index.client.count(index.collection, exact=True).count != len(index.records)):
            raise ValueError("Course index is incomplete or belongs to a different release")
        return index
    except BaseException:
        index.client.close()
        raise


@asynccontextmanager
async def shared_index(root: Path, directory: Path) -> AsyncIterator[Any]:
    loading = asyncio.create_task(asyncio.to_thread(load_course_index, directory, root))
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
async def course_tutor(root: Path, content_root: Path, directory: Path,
                       settings: Settings, client: httpx.AsyncClient,
                       lesson: PreparedLesson) -> AsyncIterator[tuple[Pipeline, TeachingContext]]:
    async with shared_index(root, directory) as index:
        retrieval = load_retrieval_settings(root)
        teaching = lesson_teaching(lesson)
        source = relay_content(content_root)
        pipeline = build_course_pipeline(settings, client,
            router=GeminiRouter(client, retrieval.gemini_api_key, list(retrieval.models)),
            index=index, teaching=teaching, source_topics={entry.source.topic for entry in source.entries},
            source_hash=source.source_file_sha256, log_directory=root / ".cache/logs")
        try:
            yield pipeline, teaching
        finally:
            await pipeline.close()
