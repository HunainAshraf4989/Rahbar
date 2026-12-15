import hashlib
import importlib
import io
import json
import sys
import wave
from pathlib import Path

import pytest
from pydantic import ValidationError
from rahbar.contracts.models import AudioFormat, BakedAudio
from rahbar.engine.audio import InputError
from rahbar.engine.lesson import (
    asset_file_map,
    load_asset,
    load_content,
    load_lesson,
)

from tools.prepare_lecture import assemble_bundle

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
validate_published_bundle = importlib.import_module("publish_lesson").package


@pytest.mark.parametrize("key,asset_id,folder_name,frames,publisher", [
    ("fuse-introduction", "fuse_blade_std", "fuse", 48, "Littelfuse"),
    ("battery-construction", "battery_lead_acid", "battery", 24, "GS Yuasa"),
])
def test_bundle_has_all_frames_source_and_valid_targets(tmp_path, key, asset_id,
                                                       folder_name, frames, publisher):
    asset = load_asset(asset_id, ROOT)
    content = load_content(key, ROOT)
    lesson = load_lesson(key, ROOT, asset)

    assert len(asset.views) == frames
    assert len(asset_file_map(ROOT, asset_id)) == frames * 2
    assert len(lesson.sentences) == len(content.entries)
    assert asset.sources and publisher in asset.sources[0]
    for entry, sentence in zip(content.entries, lesson.sentences):
        assert sentence.sentence_id == entry.passage_id
        assert sentence.evidence_ids == [entry.passage_id]
        assert asset.permits(sentence.visual_target)

    audio_cache = tmp_path / "audio-cache"
    audio_cache.mkdir()
    sentences = []
    for sentence in lesson.sentences:
        bake_hash = hashlib.sha256(sentence.sentence_id.encode()).hexdigest()
        stream = io.BytesIO()
        with wave.open(stream, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(b"\0\0" * 2400)
        (audio_cache / f"{bake_hash}.wav").write_bytes(stream.getvalue())
        sentences.append(sentence.model_copy(update={"audio": BakedAudio(
            path=f"/dev/lesson-audio/{bake_hash}.wav", bake_hash=bake_hash,
            format=AudioFormat(sample_rate=24000))}))
    lesson = lesson.model_copy(update={"sentences": sentences})
    folder = tmp_path / "bundle"
    assemble_bundle(ROOT, folder, key, lesson, asset, audio_cache)
    assert json.loads((folder / "lesson.json").read_text()) == lesson.model_dump(mode="json")
    assert json.loads((folder / "asset.json").read_text()) == asset.model_dump(mode="json")
    assert (folder / "lesson-source.json").read_bytes() == (ROOT / "content" / folder_name / "lesson-source.json").read_bytes()
    assert (folder / "provenance.json").is_file()
    assert (folder / "assessments.json").is_file()
    assert len(list((folder / "assets").iterdir())) == frames * 2
    _, files = validate_published_bundle(folder, "auto")
    assert len([name for name in files if name.startswith("assets/")]) == frames * 2


def test_fuse_lesson_rejects_unaddressable_visual_and_bad_provenance(tmp_path):
    asset = load_asset("fuse_blade_std", ROOT)
    broken_asset = asset.model_copy(update={
        "views": [view.model_copy(update={"visible_parts": []}) for view in asset.views],
    })
    with pytest.raises(InputError, match="unavailable part"):
        load_lesson("fuse-introduction", ROOT, broken_asset)

    source_dir = tmp_path / "content/fuse"
    source_dir.mkdir(parents=True)
    source = json.loads((ROOT / "content/fuse/lesson-source.json").read_text())
    source["source_file_sha256"] = "not-a-sha256"
    (source_dir / "lesson-source.json").write_text(json.dumps(source))
    with pytest.raises(ValidationError, match="SHA-256"):
        load_content("fuse-introduction", tmp_path)


def test_fuse_lesson_version_tracks_source_provenance(tmp_path):
    source_dir = tmp_path / "content/fuse"
    source_dir.mkdir(parents=True)
    source = json.loads((ROOT / "content/fuse/lesson-source.json").read_text())
    (source_dir / "lesson-source.json").write_text(json.dumps(source))
    (tmp_path / "asset_gen").symlink_to(ROOT / "asset_gen", target_is_directory=True)
    original = load_lesson("fuse-introduction", ROOT)
    changed = json.loads(json.dumps(source))
    changed["entries"][0]["source"]["quote"] += " Updated source quote."
    (source_dir / "lesson-source.json").write_text(json.dumps(changed))
    revised = load_lesson("fuse-introduction", tmp_path)
    assert revised.lesson_version != original.lesson_version
