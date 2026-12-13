"""Local-only lecture endpoints; accounts remain the platform owner's boundary."""

import asyncio
import hashlib
from contextlib import suppress
from pathlib import Path
from time import monotonic

from fastapi import APIRouter, FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse

from rahbar.contracts.models import AssetManifest, PreparedLesson, SessionCreate, SessionState
from rahbar.engine.audio import InputError
from rahbar.engine.bake import cached_pcm
from rahbar.engine.conversation import LessonConversation
from rahbar.engine.lesson import relay_asset, relay_lesson
from rahbar.engine.pipeline import Pipeline
from rahbar.engine.sessions import LectureConnection, SessionStore


class LectureGateway:
    def __init__(self, root: Path, directory: Path, pipeline: Pipeline,
                 store: SessionStore | None = None, *,
                 prepared: tuple[PreparedLesson, AssetManifest] | None = None,
                 course_id: str = "relay-demo") -> None:
        self.course_id = course_id
        self.directory, self.pipeline = directory, pipeline
        if prepared:
            self.lesson, self.asset = prepared
        else:
            self.asset = relay_asset(root)
            expected = relay_lesson(self.asset, root)
            self.lesson = PreparedLesson.model_validate_json((directory / "lesson.json").read_text())
            stripped = self.lesson.model_copy(update={"sentences": [
                s.model_copy(update={"audio": None}) for s in self.lesson.sentences]})
            if stripped != expected:
                raise InputError("Prepared lesson is stale; run prepare_lecture.py")
        self.audio_files = {}
        for sentence in self.lesson.sentences:
            if sentence.audio is None:
                raise InputError("Missing lesson audio")
            name = Path(sentence.audio.path).name
            if name != sentence.audio.bake_hash + ".wav":
                raise InputError("Invalid baked audio path")
            path = directory / name
            cached_pcm(path)
            if hashlib.sha256(path.read_bytes()).hexdigest() != path.with_suffix(".sha256").read_text():
                raise InputError("Corrupt baked audio")
            self.audio_files[name] = path
        self.asset_files = {Path(url.split("?")[0]).name: root / "asset_gen/out" / Path(url.split("?")[0]).name
                            for view in self.asset.views for url in (view.image, view.overlay)}
        self.store = store if store is not None else SessionStore(directory / "sessions.sqlite3")
        self.connections: dict[str, LectureConnection] = {}
        self.conversations: dict[str, tuple[float, LessonConversation]] = {}
        self.connection_lock = asyncio.Lock()
        self.closed = False

    def conversation(self, session_id: str) -> LessonConversation:
        now = monotonic()
        for sid, (updated, _) in list(self.conversations.items()):
            if sid not in self.connections and now - updated > 1800:
                del self.conversations[sid]
        if session_id not in self.conversations:
            if len(self.conversations) >= 256:
                idle = [sid for sid in self.conversations if sid not in self.connections]
                if not idle:
                    raise HTTPException(503, "lesson_capacity")
                del self.conversations[min(idle, key=lambda sid: self.conversations[sid][0])]
            self.conversations[session_id] = (now, LessonConversation())
        _, conversation = self.conversations[session_id]
        self.conversations[session_id] = (now, conversation)
        return conversation

    async def close(self) -> None:
        self.closed = True
        async def disconnect(connection: LectureConnection) -> None:
            try:
                await connection.close()
            finally:
                with suppress(RuntimeError):
                    await connection.socket.close(code=1001)
        try:
            results = await asyncio.gather(*(disconnect(connection)
                for connection in list(self.connections.values())), return_exceptions=True)
            for result in results:
                if isinstance(result, BaseException):
                    raise result
        finally:
            self.connections.clear()
            self.conversations.clear()

    async def state(self, session_id: str) -> SessionState:
        try:
            state = await asyncio.to_thread(self.store.get, session_id)
        except KeyError:
            raise HTTPException(404, "session_not_found") from None
        if state.cursor.lesson_version != self.lesson.lesson_version:
            raise HTTPException(409, "lesson_version_changed")
        return state


def register_lecture_routes(app: FastAPI) -> None:
    router = APIRouter()

    async def gateway(request: Request | WebSocket) -> LectureGateway:
        catalog = getattr(request.app.state, "catalog", None)
        key = request.query_params.get("lesson")
        if catalog is not None:
            return await catalog.resolve(key)
        if key is not None and key != "local":
            raise HTTPException(404, "lesson_not_found")
        value: LectureGateway | None = getattr(request.app.state, "lecture", None)
        if value is None or value.closed:
            raise HTTPException(503, "lecture_not_prepared")
        return value

    @router.get("/dev/lecture/catalog")
    async def catalog_entries(request: Request) -> list[dict[str, object]]:
        catalog = getattr(request.app.state, "catalog", None)
        if catalog is not None:
            return [row.summary() for row in await catalog.listing()]
        service = await gateway(request)
        return [dict(id="local", course_id=service.course_id, lesson_id=service.lesson.lesson_id,
                     count=len(service.lesson.sentences), version=service.lesson.lesson_version)]

    @router.get("/dev/lecture/preview")
    async def preview(request: Request) -> FileResponse:
        catalog = getattr(request.app.state, "catalog", None)
        if catalog is not None:
            path = await catalog.preview(request.query_params.get("lesson"))
        else:
            service = await gateway(request)
            path = service.asset_files[Path(service.asset.views[0].image).name]
        return FileResponse(path)

    @router.get("/dev/lecture", response_model=PreparedLesson)
    async def lesson(request: Request) -> PreparedLesson:
        service = await gateway(request)
        key = request.query_params.get("lesson")
        if key is None:
            return service.lesson
        sentences = []
        for sentence in service.lesson.sentences:
            if sentence.audio is None:
                raise HTTPException(503, "missing_audio")
            path = f"/dev/lesson-audio/{sentence.audio.bake_hash}.wav?lesson={key}"
            audio = sentence.audio.model_copy(update={"path": path})
            sentences.append(sentence.model_copy(update={"audio": audio}))
        return service.lesson.model_copy(update={"sentences": sentences})

    @router.get("/dev/lecture/asset", response_model=AssetManifest)
    async def asset(request: Request) -> AssetManifest:
        return (await gateway(request)).asset

    @router.get("/dev/lesson-audio/{filename}")
    async def audio(filename: str, request: Request) -> FileResponse:
        path = (await gateway(request)).audio_files.get(filename)
        if path is None:
            raise HTTPException(404, "audio_not_found")
        return FileResponse(path, media_type="audio/wav")

    @router.get("/dev/assets/{filename}")
    async def asset_file(filename: str, request: Request) -> FileResponse:
        path = (await gateway(request)).asset_files.get(filename)
        if path is None:
            raise HTTPException(404, "asset_not_found")
        return FileResponse(path, headers={"Content-Security-Policy": "default-src 'none'; sandbox",
                                           "X-Content-Type-Options": "nosniff"})

    @router.post("/dev/lecture/sessions", response_model=SessionState, status_code=201)
    async def create(selection: SessionCreate, request: Request) -> SessionState:
        service = await gateway(request)
        expected = (service.course_id, service.lesson.content_version,
                    service.lesson.unit_id, service.lesson.lesson_id)
        if (selection.course_id, selection.content_version,
                selection.unit_id, selection.lesson_id) != expected:
            raise HTTPException(409, "lesson_selection_mismatch")
        return await asyncio.to_thread(service.store.create, service.lesson, selection.visuals)

    @router.get("/dev/lecture/sessions/{session_id}", response_model=SessionState)
    async def session(session_id: str, request: Request) -> SessionState:
        return await (await gateway(request)).state(session_id)

    @router.websocket("/dev/lecture/sessions/{session_id}/events")
    async def events(socket: WebSocket, session_id: str) -> None:
        try:
            service = await gateway(socket)
            await service.state(session_id)
        except HTTPException:
            await socket.close(code=1008)
            return
        await socket.accept()
        async with service.connection_lock:
            previous = service.connections.get(session_id)
            if previous is not None:
                await previous.close()
                await previous.socket.close(code=1000)
            connection = LectureConnection(socket, await service.state(session_id), service.store,
                service.lesson, service.directory, service.pipeline, service.conversation(session_id))
            service.connections[session_id] = connection
            try:
                await connection.activate()
            except BaseException:
                await connection.close()
                del service.connections[session_id]
                raise
        try:
            await connection.run()
        finally:
            if service.connections.get(session_id) is connection:
                del service.connections[session_id]
                if not service.closed:
                    service.conversations[session_id] = (monotonic(), connection.conversation)

    app.include_router(router)
