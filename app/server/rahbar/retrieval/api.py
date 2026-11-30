"""Opt-in local text RAG app; no unauthenticated production deployment."""
import asyncio
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import Field, ValidationError

from rahbar.contracts.ports import TurnContext
from rahbar.retrieval.answer import AnswerService, StrictModel, TextAnswer
from rahbar.retrieval.gemini import QuotaExhausted
from rahbar.retrieval.memory_sessions import MemoryTextSessions
from rahbar.retrieval.orchestration import AnswerValidationError
from rahbar.retrieval.postgres import PostgresTextSessions
from rahbar.retrieval.sessions import SessionConflict, TextSessions


class TextQuestion(StrictModel):
    question: str = Field(min_length=1, max_length=2000)
    revision: int = Field(ge=0)


class TurnAnswer(TextAnswer):
    revision: int = Field(ge=1)


def create_text_app(service: AnswerService, sessions: TextSessions | PostgresTextSessions | MemoryTextSessions, version: str) -> FastAPI:
    app = FastAPI(title='Rahbar experimental text RAG')
    active: dict[str, TurnContext] = {}

    @app.post('/dev/rag/sessions', status_code=201)
    async def create() -> dict[str, str | int]:
        try:
            identifier = await asyncio.to_thread(sessions.create, version)
        except SessionConflict as exc:
            raise HTTPException(503, str(exc)) from None
        return {'session_id': identifier, 'revision': 0, 'release_version': version}

    @app.post('/dev/rag/sessions/{session_id}/turns', response_model=TurnAnswer)
    async def turn(session_id: str, request: TextQuestion) -> TurnAnswer:
        context = None
        try:
            if not request.question.strip():
                raise HTTPException(422, 'Question must not be blank')
            revision, history = await asyncio.to_thread(sessions.load, session_id, version)
            if revision != request.revision:
                raise SessionConflict('Stale session revision')
            if session_id in active:
                raise SessionConflict('A turn is already running for this session')
            context = TurnContext(session_id, uuid4().hex, revision, 'text-api', asyncio.Event())
            active[session_id] = context
            result = await service.answer(request.question, history, context=context)
            await asyncio.to_thread(sessions.append, session_id, version, revision, history,
                                    request.question, result.text)
            return TurnAnswer(**result.model_dump(), revision=revision + 1)
        except SessionConflict as exc:
            raise HTTPException(409, str(exc)) from None
        except QuotaExhausted:
            raise HTTPException(503, 'Answering provider unavailable; retry later') from None
        except (ValidationError, AnswerValidationError):
            raise HTTPException(502, 'Invalid answering output') from None
        except TimeoutError:
            raise HTTPException(504, 'Answering deadline exceeded') from None
        except RuntimeError:
            raise HTTPException(502, 'Answering provider failed') from None
        except asyncio.CancelledError:
            if context is not None and context.cancelled.is_set():
                raise HTTPException(409, 'Turn cancelled because the session ended') from None
            raise
        finally:
            if context is not None and active.get(session_id) is context:
                del active[session_id]

    @app.delete('/dev/rag/sessions/{session_id}', status_code=204)
    async def close(session_id: str) -> None:
        if not isinstance(sessions, MemoryTextSessions):
            raise HTTPException(409, 'Explicit close requires volatile session storage')
        context = active.get(session_id)
        if context is not None:
            context.cancelled.set()
        await asyncio.to_thread(sessions.close, session_id)

    return app
