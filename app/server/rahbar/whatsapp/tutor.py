"""Course-wide WhatsApp turns share the website's retrieval and speech contracts."""

import asyncio
import unicodedata
from typing import Any
from uuid import uuid4

from rahbar.contracts.ports import TurnContext
from rahbar.engine.course_pipeline import course_question, course_speech
from rahbar.providers.elevenlabs import ElevenLabs
from rahbar.retrieval.answer import AnswerService

from .meta import ChannelError


class WhatsAppTutor:
    def __init__(self, answers: AnswerService, speech: ElevenLabs) -> None:
        self.answers, self.speech = answers, speech

    def context(self) -> TurnContext:
        identity = uuid4().hex
        return TurnContext(identity, identity, 0, identity, asyncio.Event())

    async def transcribe(self, wav: bytes) -> str:
        context = self.context()
        transcript = await self.speech.transcribe_file(wav, context)
        if not transcript.final or transcript.turn_id != context.turn_id:
            raise ChannelError("No clear speech")
        return course_question(transcript.text)

    async def answer(
        self, question: str, history: list[dict[str, Any]], reference: dict[str, Any] | None
    ) -> str:
        # A reply-to selects its own thread, even when it quotes the fifth-oldest turn.
        pairs = [reference] if reference is not None else history
        turns = [{"question": pair["question"], "answer": pair["answer"]} for pair in pairs]
        result = await self.answers.answer(course_question(question), turns, context=self.context())
        if not result.text.strip() or len(result.text) > 4000:
            raise ChannelError("Unsupported reply length")
        return unicodedata.normalize("NFC", result.text)

    async def speak(self, text: str) -> bytes:
        wav, _ = await course_speech(self.speech, text, self.context())
        return wav
