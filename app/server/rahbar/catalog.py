"""Published lesson bundles, resolved by immutable lesson version, never by client URLs."""

from __future__ import annotations

import asyncio
import json
import re
from copy import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException

from rahbar.config import SupabaseSettings
from rahbar.contracts.models import AssetManifest, PreparedLesson, TeachingContext
from rahbar.engine.pipeline import Pipeline
from rahbar.lecture_api import LectureGateway
from rahbar.supabase import PostgresSessionStore, StorageError, prepare_cloud_lesson


@dataclass(frozen=True)
class Publication:
    id: str
    course_id: str
    content_version: str
    unit_id: str
    lesson_id: str
    version: str
    course: str
    title: str
    description: str
    course_ur: str | None
    title_ur: str | None
    description_ur: str | None
    reference: str
    checksum: str
    segments: list[str]

    def summary(self) -> dict[str, Any]:
        return dict(id=self.id, course_id=self.course_id, title=self.title, course=self.course,
                    description=self.description, title_ur=self.title_ur, course_ur=self.course_ur,
                    description_ur=self.description_ur, count=len(self.segments),
                    lesson_id=self.lesson_id, version=self.version)


def publications(store: PostgresSessionStore, key: str | None = None) -> list[Publication]:
    with store.connection(read=True) as db, db.cursor() as cur:
        cur.execute("""
            SELECT l.lesson_version_id::text,r.course_key,r.content_version,u.unit_key,
                   l.lesson_key,l.lesson_version,p.course_title,p.title,p.description,
                   p.course_title_ur,p.title_ur,p.description_ur,
                   coalesce(p.manifest_ref,r.manifest_ref),
                   encode(coalesce(p.manifest_sha256,r.manifest_sha256),'hex'),
                   ARRAY(SELECT s.segment_key FROM rahbar.lesson_segments s
                         WHERE s.lesson_version_id=l.lesson_version_id ORDER BY s.position)
            FROM rahbar.lesson_publications p
            JOIN rahbar.lesson_versions l USING (lesson_version_id)
            JOIN rahbar.unit_versions u USING (unit_version_id)
            JOIN rahbar.course_releases r USING (release_id)
            WHERE p.published AND (%s::uuid IS NULL OR l.lesson_version_id=%s::uuid)
            ORDER BY r.course_key,p.display_order,p.title,l.lesson_version_id
        """, (key, key))
        return [Publication(*row) for row in cur.fetchall() if row[-1]]


def read_bundle(root: Path, item: Publication) -> tuple[PreparedLesson, AssetManifest, set[str], str]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    files = manifest["files"]
    if not {"lesson.json", "asset.json", "lesson-source.json"} <= files.keys():
        raise ValueError("Incomplete lesson bundle")
    lesson = PreparedLesson.model_validate_json((root / ".cache/relay-lecture/lesson.json").read_bytes())
    asset = AssetManifest.model_validate_json((root / "asset.json").read_bytes())
    if (manifest["course_key"], lesson.content_version, lesson.unit_id, lesson.lesson_id,
        lesson.lesson_version) != (item.course_id, item.content_version, item.unit_id,
                                   item.lesson_id, item.version):
        raise ValueError("Lesson identity mismatch")
    if [s.sentence_id for s in lesson.sentences] != item.segments:
        raise ValueError("Segment order mismatch")
    for sentence in lesson.sentences:
        if sentence.visual_target and not asset.permits(sentence.visual_target):
            raise ValueError("Unknown visual target")
        if not sentence.audio or not re.fullmatch("[a-f0-9]{64}", sentence.audio.bake_hash):
            raise ValueError("Missing narration")
        for ext in (".wav", ".sha256"):
            if "audio/" + sentence.audio.bake_hash + ext not in files:
                raise ValueError("Missing audio file")
    views = []
    for view in asset.views:
        urls = {}
        for field, extensions in (("image", {".jpg", ".jpeg", ".png", ".webp"}), ("overlay", {".svg"})):
            name = Path(getattr(view, field)).name
            if Path(name).suffix.lower() not in extensions or "assets/" + name not in files:
                raise ValueError("Invalid visual asset")
            urls[field] = f"/dev/assets/{name}?lesson={item.id}"
        views.append(view.model_copy(update=urls))
    source = json.loads((root / "content/relay/lesson-source.json").read_bytes())
    topics = {entry["source"]["topic"] for entry in source["entries"]}
    fingerprint = source["source_file_sha256"]
    if not topics or not all(isinstance(t, str) and t.strip() for t in topics) or not re.fullmatch(
            "[a-f0-9]{64}", fingerprint):
        raise ValueError("Invalid source provenance")
    return lesson, asset.model_copy(update={"views": views}), topics, fingerprint


class Catalog:
    def __init__(self, cloud: SupabaseSettings, cache: Path, store: PostgresSessionStore,
                 build: Callable[[TeachingContext, set[str], str], Pipeline]) -> None:
        self.cloud, self.cache, self.store, self.build = cloud, cache, store, build
        self.loaded: dict[str, tuple[Publication, LectureGateway]] = {}
        self.locks = [asyncio.Lock() for _ in range(32)]
        self.readers = asyncio.Semaphore(3)

    async def listing(self, key: str | None = None) -> list[Publication]:
        async with self.readers:
            return await asyncio.to_thread(publications, self.store, key)

    def prepare(self, item: Publication) -> LectureGateway:
        store = copy(self.store)  # Shared connection pool, independent lesson binding.
        store.course_id = item.course_id
        root = prepare_cloud_lesson(self.cloud, self.cache, store,
                                    release=(item.reference, item.checksum))
        lesson, asset, topics, fingerprint = read_bundle(root, item)
        store.bind(lesson)
        teaching = TeachingContext(course_id=item.course_id, content_version=item.content_version,
                                   lesson_id=item.lesson_id, unit_id=item.unit_id, mode="tutor")
        pipeline = self.build(teaching, topics, fingerprint)
        return LectureGateway(root, root / ".cache/relay-lecture", pipeline, store,
                              prepared=(lesson, asset), course_id=item.course_id)

    async def selected(self, key: str | None) -> Publication:
        if key is not None and not re.fullmatch(
                "[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}", key):
            raise HTTPException(404, "lesson_not_found")
        rows = await self.listing(key)
        if not rows:
            raise HTTPException(404, "lesson_not_found")
        return rows[0]

    async def preview(self, key: str | None) -> Path:
        item = await self.selected(key)
        async with self.readers:
            return await asyncio.to_thread(prepare_cloud_lesson, self.cloud, self.cache, self.store,
                release=(item.reference, item.checksum), preview_only=True)

    async def resolve(self, key: str | None) -> LectureGateway:
        item = await self.selected(key)
        async with self.locks[hash(item.id) % len(self.locks)]:
            cached = self.loaded.get(item.id)
            if cached:
                previous, gateway = cached
                if previous.checksum != item.checksum or previous.segments != item.segments:
                    raise HTTPException(409, "publish_new_lesson_version")
                return gateway
            try:
                async with self.readers:
                    gateway = await asyncio.to_thread(self.prepare, item)
            except (OSError, ValueError, KeyError, TypeError, StorageError) as exc:
                raise HTTPException(503, "lesson_bundle_unavailable") from exc
            self.loaded[item.id] = (item, gateway)
            return gateway

    async def close(self) -> None:
        async def shutdown(gateway: LectureGateway) -> None:
            try:
                await gateway.close()
            finally:
                await gateway.pipeline.close()
        await asyncio.gather(*(shutdown(gateway) for _, gateway in self.loaded.values()))
        self.loaded.clear()
