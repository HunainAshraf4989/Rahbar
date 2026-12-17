"""Exercise real course composition through the website socket, without paid services."""

import asyncio
import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from rahbar import api, website_tutor
from rahbar.config import RetrievalSettings, Settings, SupabaseSettings
from rahbar.engine.conversation import ConfirmedReply, LessonConversation
from rahbar.engine.sessions import LectureConnection, SessionStore
from test_sessions import ROOT, Player, session
from test_sessions import prepared as prepared_lesson

prepared = prepared_lesson


@pytest.fixture
def website(prepared, monkeypatch, tmp_path):
    # This test supplies the index. Never load/download an embedding model.
    embeddings = ModuleType("sentence_transformers")
    embeddings.SentenceTransformer = Mock(side_effect=AssertionError("Unexpected model load"))
    monkeypatch.setitem(sys.modules, "sentence_transformers", embeddings)
    _, lesson, directory, _, _ = prepared
    payloads, speech, closed, compositions = [], [], [], []
    voice = SimpleNamespace(text="voice question")
    record = dict(passage_id="course-relay", canonical_text="A relay is an electromagnetic switch.",
                  provenance=[dict(location="source", source_hash="hash")], unit_ids=[])
    index = SimpleNamespace(records=[record], collection="fixture-index",
        search=Mock(return_value=[record]), client=SimpleNamespace(close=lambda: closed.append("index")))

    def handle(request):
        if request.url.host == "generativelanguage.googleapis.com":
            body = json.loads(json.loads(request.content)["contents"][0]["parts"][0]["text"])
            payloads.append(body)
            question = body["question"]
            if question == "What is the armature?" and "primary:" in request.url.path:
                return httpx.Response(503)
            if question == "fail":
                return httpx.Response(502)
            if question in {"What does it do?", "Which one?"}:
                result = dict(outcome="clarification", message="Which component do you mean?")
            elif question == "hello":
                result = dict(outcome="social", message="Hello. What would you like to learn?")
            else:
                result = dict(outcome="answered", sentences=[dict(text=record["canonical_text"],
                    citations=[dict(passage_id=record["passage_id"], quote=record["canonical_text"])])])
            result["response_language"] = "en"
            return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
                "content": {"parts": [{"text": json.dumps(result)}]}}]})
        speech.append(request.url.path)
        if request.url.path.endswith("speech-to-text"):
            return httpx.Response(200, json={"text": voice.text})
        return httpx.Response(200, content=b"\x01\x00" * 2400,
                              headers={"content-type": "audio/pcm"})

    original_client = httpx.AsyncClient

    class SharedClient(original_client):
        async def __aexit__(self, *args):
            await super().__aexit__(*args)
            closed.append("http")

    monkeypatch.setattr(api.httpx, "AsyncClient", lambda **kwargs:
        SharedClient(transport=httpx.MockTransport(handle), **kwargs))
    monkeypatch.setattr(api, "load_settings", lambda _: Settings("fixture", "voice"))
    monkeypatch.setattr(website_tutor, "load_retrieval_settings",
                        lambda _: RetrievalSettings("fixture", ("primary", "backup", "third", "fourth")))
    monkeypatch.setattr(website_tutor, "load_course_index", lambda *_: index)
    monkeypatch.setenv("RAHBAR_TUTOR_MODE", "course")
    monkeypatch.setenv("RAHBAR_COURSE_INDEX_DIRECTORY", "fixture-index")
    original_build = website_tutor.build_course_pipeline

    def build(*args, **kwargs):
        compositions.append(kwargs)
        pipeline = original_build(*args, **kwargs)
        original_close = pipeline.close

        async def close():
            await original_close()
            closed.append("pipeline")

        pipeline.close = close
        return pipeline

    monkeypatch.setattr(website_tutor, "build_course_pipeline", build)
    app = api.create_app(project_root=ROOT, lecture_directory=directory,
                         storage_settings=SupabaseSettings(""))
    with TestClient(app) as client:
        assert client.get("/health/live").json()["answer_mode"] == "course"
        assert app.state.teaching.lesson_id == lesson.lesson_id
        assert app.state.teaching.unit_id == lesson.unit_id
        assert compositions[0]["source_topics"] == {
            entry.source.topic for entry in website_tutor.relay_content(ROOT).entries}
        assert compositions[0]["source_hash"] == website_tutor.relay_content(ROOT).source_file_sha256
        yield SimpleNamespace(client=client, app=app, payloads=payloads, speech=speech, voice=voice,
                              lesson=lesson, pipeline=app.state.pipeline)
    assert closed == ["pipeline", "index", "http"]
    assert not app.state.pipeline.cache.owners
    assert not app.state.lecture.conversations


def ask(player, text):
    from uuid import uuid4
    player.send("question.text", {"text": text}, turn_id=uuid4().hex)
    events = player.audio()
    completed = player.read()
    assert completed["type"] == "turn.completed"
    return events[-1], completed["payload"]["outcome"]


def confirm(player, end):
    player.ack(end, "playback.started")
    payload = {k: end["payload"][k] for k in ("sentence_id", "stream_id")}
    player.send("playback.ended", {**payload, "client_monotonic_ms": 1.0,
                "interrupted_sample": None, "continue_lesson": False})
    event = player.read()
    assert event["type"] == "session.state" and event["payload"]["paused"]
    return event["payload"]


def test_clarification_original_question_survives_replies_and_reconnect(website):
    sid = session(website.client)
    path = f"/dev/lecture/sessions/{sid}/events"
    with website.client.websocket_connect(path) as ws:
        player = Player(ws)
        player.send("lesson.control", dict(action="play", sentence_id=None))
        narration = player.audio()[-1]
        player.ack(narration, "playback.started")
        end, outcome = ask(player, "What does it do?")
        assert outcome == "clarification"
        assert not website.app.state.lecture.conversations[sid][1].history
        assert confirm(player, end)["awaiting_clarification"]
        player.send("lesson.control", dict(action="play", sentence_id=None))
        assert player.read()["payload"]["code"] == "clarification_pending"
        end, outcome = ask(player, "Which one?")
        assert outcome == "clarification"
        confirm(player, end)
    with website.client.websocket_connect(path) as ws:
        player = Player(ws)
        assert player.state["awaiting_clarification"]
        end, outcome = ask(player, "The coil")
        assert outcome == "answered"
        assert not confirm(player, end)["awaiting_clarification"]
        player.send("lesson.control", dict(action="play", sentence_id=None))
        assert player.audio()[-1]["payload"]["sentence_id"] == narration["payload"]["sentence_id"]
    assert [p["pending_question"] for p in website.payloads] == [
        None, "What does it do?", "What does it do?"]
    assert website.payloads[2]["history"] == [
        dict(question="What does it do?", answer="Which component do you mean?"),
        dict(question="Which one?", answer="Which component do you mean?")]


def test_interrupted_and_failed_replies_do_not_become_context(website):
    sid = session(website.client)
    with website.client.websocket_connect(f"/dev/lecture/sessions/{sid}/events") as ws:
        player = Player(ws)
        end, _ = ask(player, "first")
        player.ack(end, "playback.started")
        player.ack(end, "playback.interrupted")
        assert player.read()["type"] == "session.state"
        player.send("question.text", {"text": "fail"}, turn_id="failure")
        assert player.read()["type"] == "turn.started"
        assert player.read()["type"] == "error"
        assert player.read()["payload"]["outcome"] == "failed"
        end, outcome = ask(player, "hello")
        assert outcome == "social"
        confirm(player, end)
        player.question("voice")
        end = player.audio()[-1]
        assert player.read()["payload"]["outcome"] == "answered"
        confirm(player, end)
    assert all(p["history"] == [] for p in website.payloads[:5])
    assert website.payloads[-1]["history"] == [dict(
        question="hello", answer="Hello. What would you like to learn?")]
    assert sum(path.endswith("speech-to-text") for path in website.speech) == 1
    assert [p["question"] for p in website.payloads] == [
        "first", "fail", "fail", "fail", "hello", "voice question"]


def test_replaced_connection_cannot_release_new_cache_owner(prepared):
    pipeline, lesson, directory, _, _ = prepared

    async def run():
        owners = set()
        pipeline.enter_lesson = lambda teaching, owner: owners.add(owner)
        pipeline.leave_lesson = owners.discard
        store = SessionStore(directory / "owners.sqlite3")
        state = store.create(lesson, True)
        socket = SimpleNamespace(send_json=Mock())

        async def send(_):
            pass

        socket.send_json = send
        old = LectureConnection(socket, state, store, lesson, directory, pipeline)
        await old.activate()
        await old.close()
        new = LectureConnection(socket, store.get(state.session_id), store, lesson, directory, pipeline)
        await new.activate()
        await old.close()  # Late finally block after replacement.
        assert owners == {new.owner} and old.owner != new.owner
        await new.close()
        assert not owners
    asyncio.run(run())


def test_volatile_history_is_bounded_and_keeps_pending_original():
    conversation = LessonConversation()
    for i in range(8):
        conversation.confirm(ConfirmedReply(str(i), "answer", "answered", None))
    assert [q for q, _ in conversation.history] == ["4", "5", "6", "7"]
    conversation.confirm(ConfirmedReply("original", "which?", "clarification", None))
    conversation.confirm(ConfirmedReply("reply", "which one?", "clarification", "original"))
    assert conversation.pending_question == "original"
    conversation.confirm(ConfirmedReply("answer", "done", "answered", "original"))
    assert conversation.pending_question is None


def test_course_configuration_never_silently_falls_back(tmp_path, monkeypatch):
    monkeypatch.delenv("RAHBAR_COURSE_INDEX_DIRECTORY", raising=False)
    monkeypatch.setenv("RAHBAR_TUTOR_MODE", "course")
    with pytest.raises(ValueError, match="requires RAHBAR_COURSE_INDEX_DIRECTORY"):
        website_tutor.course_directory(tmp_path)
    monkeypatch.setenv("RAHBAR_COURSE_INDEX_DIRECTORY", "course-index")
    assert website_tutor.course_directory(tmp_path) == tmp_path / "course-index"
    monkeypatch.setenv("RAHBAR_TUTOR_MODE", "relay")
    assert website_tutor.course_directory(tmp_path) is None


def test_mismatched_corpus_is_rejected_before_loading_embedding_model(tmp_path):
    (tmp_path / "index.json").write_text(json.dumps(dict(revision="pinned", model="BAAI/bge-m3")))
    (tmp_path / "validation.json").write_text(json.dumps(dict(status="passed",
        embedding_revision="pinned", passages_sha256="old-hash")))
    (tmp_path / "passages.jsonl").write_text("changed corpus")
    with pytest.raises(ValueError, match="validation does not match"):
        website_tutor.load_course_index(tmp_path, tmp_path)


def test_new_lesson_sessions_never_inherit_another_sessions_history(website):
    for text in ["first student", "second student"]:
        sid = session(website.client)
        with website.client.websocket_connect(f"/dev/lecture/sessions/{sid}/events") as ws:
            player = Player(ws)
            end, _ = ask(player, text)
            confirm(player, end)
    assert all(payload["history"] == [] for payload in website.payloads)


def test_shutdown_drains_active_connection_work_and_releases_ownership(website):
    gateway = website.app.state.lecture
    sid = session(website.client)
    closed = []

    async def setup():
        async def send(_):
            pass

        async def close(**_):
            closed.append("socket")

        connection = LectureConnection(SimpleNamespace(send_json=send, close=close),
            await gateway.state(sid), gateway.store, gateway.lesson, gateway.directory,
            gateway.pipeline, gateway.conversation(sid))
        gateway.connections[sid] = connection
        await connection.activate()
        started = asyncio.Event()

        async def work():
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.append("work")

        connection.task = asyncio.create_task(work())
        await started.wait()
        assert website.pipeline.cache.owners == {connection.owner}

    website.client.portal.call(setup)
    website.client.portal.call(api.close_lecture, website.app)
    assert closed == ["work", "socket"]
    assert not website.pipeline.cache.owners
    assert not gateway.connections and not gateway.conversations


@pytest.mark.parametrize("question", ["What is the armature?", "آرمیچر کیا ہے؟"])
def test_course_answer_selects_armature_cutaway(website, question):
    sid = session(website.client)
    with website.client.websocket_connect(f"/dev/lecture/sessions/{sid}/events") as ws:
        player = Player(ws)
        player.send("question.text", {"text": question}, turn_id="armature")
        events = player.audio()
        reply = next(e["payload"] for e in events if e["type"] == "sentence.approved")
        if question == "What is the armature?":
            assert len(website.payloads) == 2
            assert website.payloads[0] == website.payloads[1]
        assert reply["evidence_ids"] == ["course-relay"]
        target = reply["visual_target"]
        assert target and (target["view_id"], target["part_id"]) == ("cutaway", "armature")


def test_spoken_armature_and_ambiguous_question(website):
    website.voice.text = "relay ka Armature kya hai?"
    sid = session(website.client)
    with website.client.websocket_connect(f"/dev/lecture/sessions/{sid}/events") as ws:
        player = Player(ws)
        player.question()
        events = player.audio()
        reply = next(e["payload"] for e in events if e["type"] == "sentence.approved")
        assert reply["visual_target"]["part_id"] == "armature"
        assert reply["visual_target"]["view_id"] == "cutaway"
        assert player.read()["payload"]["outcome"] == "answered"
        confirm(player, events[-1])
        player.send("question.text", {"text": "Compare coil and armature"}, turn_id="compare")
        events = player.audio()
        reply = next(e["payload"] for e in events if e["type"] == "sentence.approved")
        assert reply["visual_target"] is None


def test_visual_lookup_requires_a_valid_lesson_cue(website):
    from rahbar.engine.sessions import answer_target

    asset = website.app.state.lecture.asset
    lesson = website.lesson
    assert answer_target(lesson, asset, "armature", ["a", "b"]).part_id == "armature"
    assert answer_target(lesson, asset, "armatures", ["a"]) is None
    assert answer_target(lesson, asset, "armature", []) is None
    wrong = asset.model_copy(update={"asset_version": "different"})
    assert answer_target(lesson, wrong, "armature", ["a"]) is None
