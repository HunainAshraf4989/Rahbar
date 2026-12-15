"""Local integration endpoint. Not the authenticated production session gateway."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse, Response

from rahbar.bootstrap import build_course_answers, build_course_pipeline, build_pipeline
from rahbar.catalog import Catalog
from rahbar.config import (
    SupabaseSettings,
    load_retrieval_settings,
    load_settings,
    load_supabase_settings,
)
from rahbar.contracts.models import TeachingContext
from rahbar.contracts.ports import TurnContext
from rahbar.engine.audio import InputError
from rahbar.engine.lesson import relay_passages
from rahbar.engine.pipeline import Pipeline
from rahbar.engine.runtime import ProviderError
from rahbar.lecture_api import LectureGateway, register_lecture_routes
from rahbar.lesson_access import LessonAccess
from rahbar.retrieval.gemini import GeminiRouter
from rahbar.supabase import PostgresSessionStore, StorageError, prepare_cloud_lesson
from rahbar.website_tutor import course_directory, course_tutor, lesson_teaching, shared_index

logger = logging.getLogger("rahbar.turns")


def create_app(pipeline: Pipeline | None = None, *, project_root: Path | None = None,
               lecture_directory: Path | None = None,
               storage_settings: SupabaseSettings | None = None,
               teaching: TeachingContext | None = None) -> FastAPI:
    root = project_root or Path.cwd()
    directory = lecture_directory or root / ".cache/relay-lecture"

    def prepare_gateway(app: FastAPI, content_root: Path, content_directory: Path,
                        store: PostgresSessionStore | None) -> None:
        app.state.lecture = None
        if (content_directory / "lesson.json").exists():
            app.state.lecture = LectureGateway(content_root, content_directory, app.state.pipeline, store)
            app.state.teaching = lesson_teaching(app.state.lecture.lesson)
            if store is not None:
                store.bind(app.state.lecture.lesson)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        cloud = storage_settings or (load_supabase_settings(root) if pipeline is None else None)
        app.state.catalog = None
        store = None
        content_root, content_directory = root, directory
        try:
            if cloud is not None and any((cloud.database_url, cloud.url, cloud.secret_key)):
                if not all((cloud.database_url, cloud.url, cloud.secret_key)):
                    raise StorageError("Incomplete Supabase configuration")
                store = await asyncio.to_thread(PostgresSessionStore, cloud)
                directory_index = course_directory(root) if pipeline is None else None
                if directory_index is not None:
                    app.state.storage_backend = "supabase"
                    app.state.answer_mode = "course"
                    settings = load_settings(root / ".env")
                    retrieval = load_retrieval_settings(root)
                    async with httpx.AsyncClient(follow_redirects=False) as client, shared_index(
                            root, directory_index) as index:
                        router = GeminiRouter(client, retrieval.gemini_api_key, list(retrieval.models))

                        def build(context: TeachingContext, topics: set[str], fingerprint: str) -> Pipeline:
                            return build_course_pipeline(settings, client, router=router, index=index,
                                teaching=context, source_topics=topics, source_hash=fingerprint,
                                log_directory=root / ".cache/logs")

                        catalog = Catalog(cloud, root / ".cache/supabase-runtime", store, build)
                        app.state.catalog = catalog
                        app.state.course_answers = build_course_answers(router, index, root / ".cache/logs")
                        try:
                            yield
                        finally:
                            await catalog.close()
                    return
                content_root = await asyncio.to_thread(prepare_cloud_lesson, cloud,
                                                       root / ".cache/supabase-runtime", store)
                content_directory = content_root / ".cache/relay-lecture"
            app.state.storage_backend = "supabase" if store is not None else "sqlite"
            if pipeline is not None:
                app.state.pipeline = pipeline
                app.state.answer_mode = "dummy"
                app.state.teaching = teaching or TeachingContext(
                    course_id="dummy", content_version="dummy-v1",
                    unit_id="dummy", lesson_id="dummy", mode="tutor")
                try:
                    await asyncio.to_thread(prepare_gateway, app, content_root, content_directory, store)
                    yield
                finally:
                    await close_lecture(app, pipeline)
                return
            settings = load_settings(root / ".env")
            async with httpx.AsyncClient(follow_redirects=False) as client:
                index_directory = course_directory(root)
                if index_directory is not None:
                    from rahbar.contracts.models import PreparedLesson
                    lesson = PreparedLesson.model_validate_json(
                        (content_directory / "lesson.json").read_text(encoding="utf-8"))
                    async with course_tutor(root, content_root, index_directory, settings, client, lesson) as composed:
                        app.state.pipeline, app.state.teaching = composed
                        app.state.answer_mode = "course"
                        try:
                            await asyncio.to_thread(prepare_gateway, app, content_root, content_directory, store)
                            yield
                        finally:
                            await close_lecture(app)
                    return
                app.state.pipeline, app.state.teaching = build_pipeline(settings, client,
                                                                        relay_passages(content_root))
                app.state.answer_mode = settings.answer_mode
                try:
                    await asyncio.to_thread(prepare_gateway, app, content_root, content_directory, store)
                    yield
                finally:
                    await close_lecture(app, app.state.pipeline)
        finally:
            if store is not None:
                await asyncio.to_thread(store.close)

    app = FastAPI(title="Rahbar local voice integration", lifespan=lifespan)
    register_lecture_routes(app, root)
    if pipeline is None and storage_settings is None:
        # Standalone launch has no account provider. Fail closed for lesson requests.
        app.add_middleware(LessonAccess)

    @app.exception_handler(StorageError)
    async def storage_error(request: Request | WebSocket, exc: StorageError) -> JSONResponse | None:
        if isinstance(request, WebSocket):
            await request.close(code=1011)
            return None
        return JSONResponse({"code": "storage_unavailable"}, status_code=503)

    @app.middleware("http")
    async def lecture_headers(request: Request,
                              call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        if request.url.path.startswith("/dev/lecture"):
            response.headers["X-Content-Review"] = "draft"
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        return {"status": "ok", "answer_mode": app.state.answer_mode, "stt_streaming": "false",
                "storage_backend": app.state.storage_backend}

    @app.post("/dev/voice-turn", response_class=Response)
    async def voice_turn(request: Request) -> Response:
        turn_id = uuid4().hex
        headers = {"Cache-Control": "no-store", "X-Turn-ID": turn_id}
        if request.headers.get("content-type", "").split(";")[0] != "audio/wav":
            return JSONResponse({"code": "expected_audio_wav"}, 415, headers=headers)
        audio = bytearray()
        async for chunk in request.stream():
            audio.extend(chunk)
            if len(audio) > 960_044:
                return JSONResponse({"code": "audio_too_large"}, 413, headers=headers)
        context = TurnContext(turn_id, turn_id, 0, turn_id, asyncio.Event())
        if app.state.catalog is not None:
            gateway = await app.state.catalog.resolve(request.query_params.get("lesson"))
            teaching = lesson_teaching(gateway.lesson).model_copy(update={"course_id": gateway.course_id})
            active_pipeline = gateway.pipeline
        else:
            teaching = app.state.teaching
            active_pipeline = app.state.pipeline
        async def disconnect() -> None:
            while not await request.is_disconnected():
                await asyncio.sleep(0.1)
            context.cancelled.set()
        monitor = asyncio.create_task(disconnect())
        try:
            async with asyncio.timeout(100):
                result = await active_pipeline.run(bytes(audio), teaching, context)
            logger.info("turn=%s outcome=%s timings_ms=%s providers=%s", turn_id, result.outcome,
                        result.timings_ms, [(p.provider, p.model, p.mock) for p in result.providers])
            return Response(result.wav, media_type="audio/wav", headers={
                **headers, "X-Outcome": result.outcome, "X-Answer-Mode": app.state.answer_mode,
            })
        except InputError as exc:
            return JSONResponse({"code": "invalid_turn", "message": str(exc)}, 422, headers=headers)
        except ProviderError as exc:
            return JSONResponse(exc.failure.model_dump(), 502, headers=headers)
        except TimeoutError:
            return JSONResponse({"code": "turn_timeout"}, 504, headers=headers)
        except asyncio.CancelledError:
            context.cancelled.set()
            raise
        finally:
            monitor.cancel()
            await asyncio.gather(monitor, return_exceptions=True)

    return app


async def close_lecture(app: FastAPI, pipeline: Pipeline | None = None) -> None:
    gateway = getattr(app.state, "lecture", None)
    try:
        if gateway is not None:
            await gateway.close()
    finally:
        if pipeline is not None:
            await pipeline.close()
