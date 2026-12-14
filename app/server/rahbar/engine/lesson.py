"""Load authored lesson content and its published visual asset."""

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Literal

from pydantic import field_validator

from rahbar.contracts.models import (
    ID,
    AssetManifest,
    AssetView,
    Count,
    LessonSentence,
    Model,
    Part,
    Passage,
    PreparedLesson,
    SpeechText,
    VisualTarget,
)
from rahbar.engine.audio import InputError

LESSON_NORMALIZER = "relay-lesson-authored-v1"
LESSON_ASSETS = {
    "relay-demo": "relay_4pin",
    "fuse-introduction": "fuse_blade_std",
    "battery-construction": "battery_lead_acid",
}
COMPONENT_FRAME_COUNTS = {"fuse_blade_std": 24, "battery_lead_acid": 12}


class Source(Model):
    file: ID
    topic: ID
    row: Count
    url: ID
    quote: ID
    transcript_sha256: str

    @field_validator("transcript_sha256")
    @classmethod
    def transcript_hash_format(cls, value: str) -> str:
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value.lower()):
            raise ValueError("source transcript hash must be a SHA-256 hex digest")
        return value


class Entry(Model):
    passage_id: str
    text: str
    cue: str
    view: str
    part: str
    frame_id: str | None = None
    source: Source


class LessonContent(Model):
    title: str
    review_status: Literal["draft"]
    scope: str
    source_file_sha256: str
    entries: list[Entry]

    @field_validator("source_file_sha256")
    @classmethod
    def source_hash_format(cls, value: str) -> str:
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value.lower()):
            raise ValueError("source file hash must be a SHA-256 hex digest")
        return value


def relay_asset(root: Path) -> AssetManifest:
    directory = root / "asset_gen/out"
    raw = json.loads((directory / "relay_4pin_views.json").read_text())
    parts = json.loads((directory / "relay_4pin.parts.json").read_text())
    digest = hashlib.sha256()
    views = []
    for name, view in raw["views"].items():
        image, overlay = directory / view["png"], directory / view["svg"]
        digest.update(image.read_bytes())
        digest.update(overlay.read_bytes())
        svg = ET.parse(overlay).getroot()
        visible = {node.attrib["id"] for node in svg if node.attrib.get("class") == "part"}
        if visible != set(view["parts"]):
            raise InputError("Asset visibility does not match retained overlay")
        _, _, width, height = map(int, svg.attrib["viewBox"].split())
        views.append(AssetView(view_id=name, image=f"/dev/assets/{image.name}",
                               overlay=f"/dev/assets/{overlay.name}", width=width,
                               height=height, visible_parts=sorted(visible)))
    return AssetManifest(
        asset_id=raw["asset_id"], asset_version=digest.hexdigest(), variant="4-pin relay",
        sources=raw["sources"], review_status="draft", views=views,
        parts=[Part(part_id=p["id"], label_en=p["label_en"],
                    label_ur=p["label_ur"] or p["label_en"],
                    spoken_ur=p["spoken_ur"] or p["label_ur"] or p["label_en"])
               for p in parts["parts"]],
    )


def component_asset(root: Path, asset_id: str) -> AssetManifest:
    """Load a rendered component package as contract views."""
    if asset_id not in COMPONENT_FRAME_COUNTS:
        raise ValueError(f"Unknown component asset: {asset_id}")
    directory = root / "asset_gen/out/components" / asset_id
    manifest_path = directory / "manifest.json"
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(manifest_path.read_bytes())
    views = []
    part_map = raw["parts"]
    for name in ("exterior", "cutaway"):
        frames = raw.get("views", {}).get(name)
        frame_count = COMPONENT_FRAME_COUNTS[asset_id]
        if not isinstance(frames, list) or len(frames) != frame_count:
            raise InputError(f"{asset_id} must contain {frame_count} frames per view")
        for frame in frames:
            index = frame.get("index")
            if not isinstance(index, int) or not 0 <= index < frame_count:
                raise InputError(f"{asset_id} has an invalid frame index")
            image, overlay = directory / frame["png"], directory / frame["svg"]
            image_bytes, svg_bytes = image.read_bytes(), overlay.read_bytes()
            for key, data in (("png", image_bytes), ("svg", svg_bytes)):
                expected_hash = frame.get("sha256", {}).get(key)
                if not expected_hash or hashlib.sha256(data).hexdigest() != expected_hash:
                    raise InputError(f"{asset_id} checksum does not match its manifest")
            digest.update(image_bytes)
            digest.update(svg_bytes)
            svg = ET.fromstring(svg_bytes)
            visible = {node.attrib["id"] for node in svg if node.attrib.get("class") == "part"}
            if visible != set(frame.get("parts", [])) or not visible <= set(part_map):
                raise InputError(f"{asset_id} visibility does not match its retained overlay")
            try:
                _, _, width, height = map(int, svg.attrib["viewBox"].split())
            except (KeyError, ValueError) as exc:
                raise InputError(f"{asset_id} has an invalid overlay viewBox") from exc
            if (width, height) != (raw["width"], raw["height"]):
                raise InputError(f"{asset_id} dimensions do not match its manifest")
            prefix = f"/dev/assets/{asset_id}/"
            views.append(AssetView(view_id=name, frame_id=f"{index:02d}",
                                   image=prefix + image.name, overlay=prefix + overlay.name,
                                   width=width, height=height, visible_parts=sorted(visible)))
    sources = [f"{item['publisher']}: {item.get('document') or item['basis']} ({item['url']})"
               for item in raw.get("sources", [])]
    if not sources:
        raise InputError(f"{asset_id} has no provenance sources")
    return AssetManifest(
        asset_id=asset_id, asset_version=digest.hexdigest(), variant=raw["variant"],
        sources=sources, review_status="draft", views=views,
        parts=[Part(part_id=part_id, label_en=labels[0], label_ur=labels[1], spoken_ur=labels[1])
               for part_id, labels in part_map.items()],
    )


def load_asset(asset_id: str, root: Path) -> AssetManifest:
    if asset_id == "relay_4pin":
        return relay_asset(root)
    if asset_id in {"fuse_blade_std", "battery_lead_acid"}:
        return component_asset(root, asset_id)
    raise ValueError(f"Unknown lesson asset: {asset_id}")


def lesson_asset_id(lesson_key: str) -> str:
    try:
        return LESSON_ASSETS[lesson_key]
    except KeyError:
        raise ValueError(f"Unknown lesson: {lesson_key}") from None


def asset_file_map(root: Path, asset_id: str) -> dict[str, Path]:
    """Return the exact API-relative filenames included for an asset."""
    asset = load_asset(asset_id, root)
    prefix = "/dev/assets/"
    base = (root / "asset_gen/out/components" if asset_id in COMPONENT_FRAME_COUNTS
            else root / "asset_gen/out")
    return {url.removeprefix(prefix): base / url.removeprefix(prefix)
            for view in asset.views for url in (view.image, view.overlay)}


def relay_content(root: Path) -> LessonContent:
    return LessonContent.model_validate_json((root / "content/relay/lesson-source.json").read_text())


def load_content(lesson_key: str, root: Path) -> LessonContent:
    paths = {"relay-demo": "content/relay/lesson-source.json",
             "fuse-introduction": "content/fuse/lesson-source.json",
             "battery-construction": "content/battery/lesson-source.json"}
    try:
        path = root / paths[lesson_key]
    except KeyError:
        raise ValueError(f"Unknown lesson: {lesson_key}") from None
    return LessonContent.model_validate_json(path.read_text(encoding="utf-8"))


def lesson_directory(root: Path, lesson_key: str) -> Path:
    if lesson_key == "relay-demo":
        return root / ".cache/relay-lecture"
    if lesson_key == "fuse-introduction":
        return root / ".cache/lessons/fuse-introduction"
    if lesson_key == "battery-construction":
        return root / ".cache/lessons/battery-construction"
    raise ValueError(f"Unknown lesson: {lesson_key}")


def relay_passages(root: Path) -> list[Passage]:
    data = relay_content(root)
    passages = []
    for entry in data.entries:
        source = entry.source
        passages.append(Passage(
            passage_id=entry.passage_id, canonical_text=entry.text,
            source_location=f'{source.file}#topic={source.topic}&row={source.row}',
            source_hash=hashlib.sha256(entry.text.encode()).hexdigest(),
            unit_ids=["relay"], track_ids=["electrical-devices"],
            content_version="relay-demo-v1", review_status="draft", safety="ordinary"))
    return passages


def relay_lesson(asset: AssetManifest, root: Path) -> PreparedLesson:
    return _prepared_lesson("relay-demo", asset, load_content("relay-demo", root), root)


def load_lesson(lesson_key: str, root: Path, asset: AssetManifest | None = None) -> PreparedLesson:
    asset_id = lesson_asset_id(lesson_key)
    content = load_content(lesson_key, root)
    return _prepared_lesson(lesson_key, asset or load_asset(asset_id, root), content, root)


def _prepared_lesson(lesson_key: str, asset: AssetManifest, data: LessonContent,
                     root: Path) -> PreparedLesson:
    sentences = []
    for entry in data.entries:
        target = VisualTarget(asset_id=asset.asset_id, asset_version=asset.asset_version,
                              view_id=entry.view,
                              frame_id=(entry.frame_id or ("00" if asset.asset_id != "relay_4pin" else None)),
                              part_id=entry.part)
        if not asset.permits(target):
            raise InputError("Lesson targets an unavailable part")
        text = entry.cue + " " + entry.text
        if re.search(r"[\d\u0900-\u097f()\[\]]", text):
            raise InputError("Lesson requires unsupported speech normalization")
        sentences.append(LessonSentence(sentence_id=entry.passage_id, canonical_text=text,
                                        evidence_ids=[entry.passage_id], visual_target=target))
    if len({s.sentence_id for s in sentences}) != len(sentences):
        raise InputError("Duplicate lesson sentence")
    sentence_json = "".join(s.model_dump_json() for s in sentences)
    if lesson_key == "relay-demo":
        version = hashlib.sha256(sentence_json.encode()).hexdigest()
    else:
        source_path = root / {
            "fuse-introduction": "content/fuse/lesson-source.json",
            "battery-construction": "content/battery/lesson-source.json",
        }[lesson_key]
        source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
        version = hashlib.sha256((source_hash + asset.asset_version + sentence_json).encode()).hexdigest()
    unit_id = {"relay-demo": "relay", "fuse-introduction": "fuse",
               "battery-construction": "battery"}[lesson_key]
    content_version = {"relay-demo": "relay-demo-v1",
                       "fuse-introduction": "fuse-introduction-v1",
                       "battery-construction": "battery-construction-v1"}[lesson_key]
    return PreparedLesson(lesson_id=lesson_key, lesson_version=version, unit_id=unit_id,
                          content_version=content_version, sentences=sentences)


def lesson_speech(sentence: LessonSentence, lesson: PreparedLesson) -> SpeechText:
    if sentence not in lesson.sentences:
        raise InputError("Sentence is not in the authored lesson")
    if re.search(r"[\d\u0900-\u097f()\[\]]", sentence.canonical_text):
        raise InputError("Lesson requires unsupported speech normalization")
    # This small draft contains no digits, units, brackets or procedural instructions.
    return SpeechText(sentence_id=sentence.sentence_id, text=sentence.canonical_text,
                      normalizer_version=LESSON_NORMALIZER)
