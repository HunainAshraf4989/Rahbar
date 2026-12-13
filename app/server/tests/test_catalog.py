"""Two unrelated publications, real bundle parsing, HTTP and WebSocket playback."""
import hashlib
import json
from dataclasses import replace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from rahbar import catalog
from rahbar.config import SupabaseSettings
from rahbar.engine.audio import pcm_to_wav
from rahbar.engine.sessions import SessionStore
from rahbar.lecture_api import register_lecture_routes
from test_sessions import Player
from test_sessions import prepared as baked

prepared = baked


class TestStoreForLessons(SessionStore):
    __test__ = False

    def bind(self, lesson):
        self.path = self.path.with_name(lesson.lesson_id + ".sqlite")
        SessionStore.__init__(self, self.path)


def bundle(root, key, sample):
    root.mkdir()
    narration = root / ".cache/relay-lecture"
    narration.mkdir(parents=True)
    source = root / "content/relay"
    source.mkdir(parents=True)
    images = root / "asset_gen/out"
    images.mkdir(parents=True)
    digest = hashlib.sha256(key.encode()).hexdigest()
    wav = pcm_to_wav(bytes([sample, 0]) * 2400)
    (narration / (digest + ".wav")).write_bytes(wav)
    (narration / (digest + ".sha256")).write_text(hashlib.sha256(wav).hexdigest())
    (images / "front.png").write_bytes(key.encode())
    (images / "front.svg").write_text("<svg/>")
    visual = dict(asset_id=key, asset_version="a1", view_id="front", part_id="body")
    asset = dict(asset_id=key, asset_version="a1", variant=key, sources=["manual"],
                 review_status="draft", parts=[dict(part_id="body", label_en=key,
                 label_ur=key, spoken_ur=key)], views=[dict(view_id="front", image="front.png",
                 overlay="front.svg", width=200, height=100, visible_parts=["body"])])
    (root / "asset.json").write_text(json.dumps(asset))
    audio = dict(path="/dev/lesson-audio/" + digest + ".wav", bake_hash=digest,
                 format=dict(sample_rate=24000))
    lesson = dict(lesson_id=key, lesson_version="v-" + key, unit_id="parts", content_version="v1",
                  sentences=[dict(sentence_id=key, canonical_text=key, evidence_ids=[key],
                                  visual_target=visual, audio=audio)])
    (narration / "lesson.json").write_text(json.dumps(lesson))
    (source / "lesson-source.json").write_text(json.dumps(dict(source_file_sha256=digest,
                    entries=[dict(source=dict(topic=key))])))
    files = ["asset.json", "lesson.json", "lesson-source.json", "assets/front.png",
             "assets/front.svg", "audio/" + digest + ".wav", "audio/" + digest + ".sha256"]
    (root / "manifest.json").write_text(json.dumps(dict(course_key="electric", files=dict.fromkeys(files))))
    return catalog.Publication(str(uuid4()), "electric", "v1", "parts", key, "v-" + key,
                               "Electrical", key, "", None, None, None, key, digest, [key])


def test_publish_switch_resume_and_hide(prepared, tmp_path, monkeypatch):
    pipeline = prepared[0]
    first = bundle(tmp_path / "lamp", "lamp", 1)
    second = bundle(tmp_path / "motor", "motor", 2)
    rows = [first]
    built = []
    monkeypatch.setattr(catalog, "publications",
                        lambda store, key: [r for r in rows if key is None or r.id == key])
    monkeypatch.setattr(catalog, "prepare_cloud_lesson",
                        lambda *args, release: tmp_path / release[0])

    def build(teaching, topics, fingerprint):
        built.append((teaching.course_id, teaching.lesson_id, topics, fingerprint))
        return pipeline

    app = FastAPI()
    register_lecture_routes(app)
    app.state.catalog = catalog.Catalog(SupabaseSettings("test"), tmp_path,
                                       TestStoreForLessons(tmp_path / "db"), build)
    with TestClient(app) as client:
        url = "/dev/lecture"
        assert len(client.get(url + "/catalog").json()) == 1
        rows.append(second)
        assert len(client.get(url + "/catalog").json()) == 2
        assert client.get(url + "?lesson=bad").status_code == 404
        sessions = []
        for item in rows:
            suffix = "?lesson=" + item.id
            lesson = client.get(url + suffix).json()
            assert lesson["lesson_id"] == item.lesson_id
            sentence = lesson["sentences"][0]
            assert client.get(sentence["audio"]["path"]).content[:4] == b"RIFF"
            view = client.get(url + "/asset" + suffix).json()["views"][0]
            assert client.get(view["image"]).content == item.lesson_id.encode()
            assert client.get(view["overlay"]).content == b"<svg/>"
            selection = dict(course_id="electric", content_version="v1", unit_id="parts",
                             lesson_id=item.lesson_id)
            response = client.post(url + "/sessions" + suffix, json=selection)
            sid = response.json()["session_id"]
            path = url + "/sessions/" + sid
            sessions.append(path)
            with client.websocket_connect(path + "/events" + suffix) as socket:
                player = Player(socket)
                assert player.state["context"]["course_id"] == "electric"
                player.send("lesson.control", dict(action="play", sentence_id=None))
                end = player.audio()[-1]
                assert end["payload"]["sentence_id"] == item.lesson_id
                player.ack(end, "playback.started")
                player.ack(end)
                assert player.read()["payload"]["cursor"]["revision"] == 1
        assert client.get(sessions[0] + "?lesson=" + second.id).status_code == 404
        assert client.get(sessions[0] + "?lesson=" + first.id).json()["cursor"]["revision"] == 1
        assert built == [("electric", r.lesson_id, {r.lesson_id}, r.checksum) for r in rows]
        rows.pop()
        assert client.get(url + "?lesson=" + second.id).status_code == 404


def test_rejects_mismatched_bundle(tmp_path):
    item = bundle(tmp_path / "motor", "motor", 2)
    for invalid in [replace(item, lesson_id="other"), replace(item, segments=["wrong"])]:
        with pytest.raises(ValueError):
            catalog.read_bundle(tmp_path / "motor", invalid)
