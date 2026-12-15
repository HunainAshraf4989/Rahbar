"""One release-bound source cache shared by active lesson connections and turns."""
from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, Any

from rahbar.engine.tracing import PipelineLog
from rahbar.retrieval.mapping import mapping_key
from rahbar.retrieval.native_index import NativeIndex, NativeLessonScope

if TYPE_CHECKING:
    from rahbar.retrieval.lesson_cache import LessonEvidenceCache


def source_units(records: list[dict[str, Any]], topics: set[str], source_hash: str) -> tuple[str, ...]:
    """Exact normalized topic AND source-file provenance join, never semantic guessing."""
    keys = {mapping_key(topic) for topic in topics}
    return tuple(sorted({unit for row in records
        if keys.intersection(mapping_key(topic) for topic in row.get('topics', []))
        and any(p.get('source_hash') == source_hash for p in row.get('provenance', []))
        for unit in row.get('unit_ids', [])}))


class LessonCacheLifecycle:
    def __init__(self, index: Any, unit_ids: tuple[str, ...], *, lesson_id: str,
                 content_version: str, ttl_seconds: float = 1800,
                 log_path: Path = Path('.cache/logs/retrieval.jsonl')) -> None:
        if not 0 < ttl_seconds <= 86400:
            raise ValueError('Invalid cache lifetime')
        self.index, self.unit_ids = index, unit_ids
        self.lesson_id, self.content_version = lesson_id, content_version
        self.ttl_seconds = ttl_seconds
        self.logger = PipelineLog(log_path).logger
        self.owners: set[str] = set()
        self.cache: LessonEvidenceCache | NativeLessonScope | None = None
        self.lock = threading.Lock()
        self.wake = asyncio.Event()
        self.task: asyncio.Task[None] | None = None
        self.generation = 0
        self.closed = False

    def log(self, event: str, **fields: object) -> None:
        self.logger.info(json.dumps(dict(event=event, lesson_id=self.lesson_id,
            content_version=self.content_version, index_version=self.index.collection,
            timestamp=datetime.now(timezone.utc).isoformat(), **fields)))

    def acquire(self, owner: str) -> None:
        if self.closed:
            raise RuntimeError('Lesson cache is closed')
        self.owners.add(owner)
        if not self.unit_ids:
            self.log('cache.unmapped')
            return
        self.wake.set()
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._maintain())

    def release(self, owner: str) -> None:
        self.owners.discard(owner)
        if not self.owners:
            self.generation += 1
            with self.lock:
                self.cache = None
            self.wake.set()
            self.log('cache.released')

    def search(self, question: str, k: int = 10) -> list[dict[str, Any]]:
        with self.lock:
            cache = self.cache
        if cache is None or (cache.collection, cache.revision) != (self.index.collection, self.index.revision):
            return []
        hits = cache.search(question, k)
        with self.lock:
            # A last-session close or refresh must fence an in-flight cache search.
            return hits if self.cache is cache and (cache.collection, cache.revision) == (
                self.index.collection, self.index.revision) else []

    async def _maintain(self) -> None:
        refresh_at = 0.
        while self.owners and not self.closed:
            self.wake.clear()
            with self.lock:
                cache = self.cache
            if cache is not None and (cache.collection, cache.revision) != (
                    self.index.collection, self.index.revision):
                with self.lock:
                    self.cache = None
                refresh_at = 0.
            if monotonic() >= refresh_at:
                generation = self.generation
                candidate: NativeLessonScope | LessonEvidenceCache
                if isinstance(self.index, NativeIndex):
                    candidate = NativeLessonScope(self.index, self.unit_ids, self.ttl_seconds)
                else:
                    from rahbar.retrieval.lesson_cache import LessonEvidenceCache

                    candidate = LessonEvidenceCache(self.index, self.unit_ids, ttl_seconds=self.ttl_seconds)
                self.log('cache.warm_started')
                try:
                    count = await asyncio.to_thread(candidate.warm)
                except Exception as exc:
                    # Cache is an optional optimization. Log the failure, retain only
                    # unexpired evidence, and retry with a bounded interval.
                    self.log('cache.warm_failed', error_type=type(exc).__name__)
                    refresh_at = monotonic() + min(30., self.ttl_seconds / 2)
                else:
                    if (generation == self.generation and self.owners and not self.closed
                            and (candidate.collection, candidate.revision) == (
                                self.index.collection, self.index.revision)):
                        with self.lock:
                            self.cache = candidate
                        self.log('cache.warmed', chunks=count)
                        refresh_at = monotonic() + (self.ttl_seconds * .8 if count
                                                   else min(30., self.ttl_seconds / 2))
                    else:
                        refresh_at = 0.
                        self.log('cache.warm_discarded')
            if not self.owners or self.closed:
                break
            try:
                await asyncio.wait_for(self.wake.wait(), max(0., refresh_at - monotonic()))
            except TimeoutError:
                pass

    async def close(self) -> None:
        self.closed = True
        self.owners.clear()
        self.release('')
        if self.task is not None:
            # Drain bounded Qdrant work before its shared client is closed.
            await self.task
