"""Course answering through the voice pipeline's cancellation and playback contracts."""

import base64
import re
import unicodedata
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

from rahbar.contracts.models import ApprovedSentence, ProviderMetadata, SpeechText, TeachingContext
from rahbar.contracts.ports import STTPort, TTSPort, TurnContext
from rahbar.engine.audio import InputError, pcm_to_wav, validate_wav
from rahbar.engine.pipeline import Pipeline, TurnResult
from rahbar.engine.runtime import ProviderError, check_cancelled
from rahbar.engine.tracing import PipelineLog, TurnTrace
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.cache_lifecycle import LessonCacheLifecycle
from rahbar.retrieval.gemini import QuotaExhausted


def course_question(question_input: str) -> str:
    # Representation normalization only: no linguistic rewriting or inferred intent.
    question = ' '.join(unicodedata.normalize('NFC', question_input).split())
    if not 1 <= len(question) <= 2000 or re.search(r'[\u0900-\u097f]', question):
        raise InputError('Repeat the question in Urdu or English')
    return question


async def course_speech(tts: TTSPort, text: str,
                        context: TurnContext) -> tuple[bytes, list[ProviderMetadata]]:
    providers = []
    speech = SpeechText(sentence_id=f'{context.turn_id}-reply',
        text=unicodedata.normalize('NFC', text), normalizer_version='course-speech-v1')
    pcm = bytearray()
    sequence = 0
    async for chunk in tts.synthesize(speech, context):
        check_cancelled(context)
        if (chunk.sample_rate != 24000 or chunk.audio.sentence_id != speech.sentence_id
                or chunk.audio.chunk_sequence != sequence):
            raise InputError('Invalid synthesized audio contract')
        sequence += 1
        pcm.extend(base64.b64decode(chunk.audio.data, validate=True))
        providers.append(chunk.metadata)
        if len(pcm) > 24000 * 2 * 60:
            raise InputError('Reply exceeds maximum duration')
    if not pcm or len(pcm) % 2:
        raise InputError('Speech provider returned invalid PCM')
    check_cancelled(context)
    return pcm_to_wav(bytes(pcm)), providers


class CoursePipeline(Pipeline):
    def __init__(self, stt: STTPort, answers: AnswerService, tts: TTSPort, *,
                 lesson_id: str, content_version: str,
                 cache: LessonCacheLifecycle | None = None,
                 log_path: Path = Path('.cache/logs/pipeline.jsonl')) -> None:
        self.stt, self.answers, self.tts = stt, answers, tts
        self.lesson_id, self.content_version = lesson_id, content_version
        self.index_version = answers.index_version
        self.observer = None
        self.log = PipelineLog(log_path)
        self.cache = cache
        if cache is not None:
            if (cache.lesson_id, cache.content_version) != (lesson_id, content_version):
                raise ValueError('Cache is bound to a different lesson release')
            answers.cached_search = cache.search

    def enter_lesson(self, teaching: TeachingContext, owner: str) -> None:
        if (teaching.lesson_id, teaching.content_version) != (self.lesson_id, self.content_version):
            raise InputError('Answer service is bound to a different lesson release')
        if self.cache is not None:
            self.cache.acquire(owner)

    def leave_lesson(self, owner: str) -> None:
        if self.cache is not None:
            self.cache.release(owner)

    async def close(self) -> None:
        if self.cache is not None:
            await self.cache.close()

    async def _run_cancellable(self, question_input: bytes | str, teaching: TeachingContext,
                               context: TurnContext) -> TurnResult:
        owner = f'turn:{context.session_id}:{context.connection_epoch}:{context.turn_id}'
        try:
            return await super()._run_cancellable(question_input, teaching, context)
        finally:
            self.leave_lesson(owner)

    async def _run(self, question_input: bytes | str, teaching: TeachingContext,
                   context: TurnContext, trace: TurnTrace) -> TurnResult:
        start = perf_counter()
        providers = []
        trace.stage('input_validation')
        if (teaching.lesson_id, teaching.content_version) != (self.lesson_id, self.content_version):
            raise InputError('Answer service is bound to a different lesson release')
        self.enter_lesson(teaching, f'turn:{context.session_id}:{context.connection_epoch}:{context.turn_id}')
        if isinstance(question_input, bytes):
            validate_wav(question_input)
            trace.stage('stt')
            transcript = await self.stt.transcribe_file(question_input, context)
            check_cancelled(context)
            if not transcript.final or transcript.turn_id != context.turn_id:
                raise InputError('Invalid final transcript identity')
            question_input = transcript.text
            providers.append(transcript.metadata)
        question = course_question(question_input)
        trace.stage('course_answering')
        check_cancelled(context)
        try:
            answer = await self.answers.answer(question, [dict(question=q, answer=a)
                for q, a in context.history], context=context,
                pending_question=context.pending_question)
        except QuotaExhausted:
            raise ProviderError('throttled', 'gemini') from None
        except (RuntimeError, ValueError, ValidationError):
            # The answering trace retains the failing stage; no provider body is exposed.
            raise ProviderError('unavailable', 'gemini') from None
        check_cancelled(context)
        answering_ms = (perf_counter() - start) * 1000
        trace.stage('speech_preparation')
        # One bounded utterance preserves the player's atomic playback/history contract.
        # ApprovedSentence is a release envelope, not a claim of expert content review.
        sentence = ApprovedSentence(sentence_id=f'{context.turn_id}-reply',
            canonical_text=answer.text, evidence_ids=answer.evidence_ids)
        trace.stage('tts')
        wav, metadata = await course_speech(self.tts, answer.text, context)
        providers.extend(metadata)
        return TurnResult(wav, answer.outcome,
            {'answering': answering_ms, 'total': (perf_counter() - start) * 1000},
            providers, question, [sentence])
