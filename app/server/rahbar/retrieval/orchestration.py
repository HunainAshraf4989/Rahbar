"""Cache-first answering with one optional full-corpus recovery; no LLM judge."""
from __future__ import annotations

import asyncio
import re
from typing import Any, Literal
from uuid import uuid4

from pydantic import Field, model_validator

from rahbar.contracts.ports import TurnContext
from rahbar.engine.runtime import check_cancelled
from rahbar.engine.tracing import PipelineLog, TurnTrace
from rahbar.language import ANSWER_LANGUAGE_POLICY, ResponseLanguage, validate_reply_language
from rahbar.retrieval.answer import (
    REFUSAL,
    AnswerService,
    QueryText,
    Sentence,
    StrictModel,
    TextAnswer,
)
from rahbar.retrieval.content_policy import prepared_fact_eligible, supplied_content_eligible
from rahbar.retrieval.prompts import TURN_RULES


class Decision(StrictModel):
    response_language: ResponseLanguage = Field(description=(
        'en: English-only question and reply. ur: Urdu, Roman Urdu or mixed question; '
        'write sentence text/message in Urdu letters with English technical terms, never Roman Urdu.'))
    outcome: Literal['answered', 'social', 'clarification', 'retrieve', 'refused']
    sentences: list[Sentence] = Field(default_factory=list, max_length=12)
    message: QueryText | None = None
    queries: list[QueryText] = Field(default_factory=list, max_length=3)

    @model_validator(mode='after')
    def one_action(self) -> Decision:
        valid = (
            (self.outcome == 'answered' and bool(self.sentences) and self.message is None and not self.queries)
            or (self.outcome in {'social', 'clarification'} and self.message is not None
                and not self.sentences and not self.queries)
            or (self.outcome == 'retrieve' and bool(self.queries) and not self.sentences and self.message is None)
            or (self.outcome == 'refused' and not self.sentences and self.message is None and not self.queries))
        if not valid:
            raise ValueError('Output must contain exactly one action')
        texts = [self.message or '', *self.queries, *(s.text for s in self.sentences)]
        if any(re.search(r'[\u0900-\u097f]', text) for text in texts):
            raise ValueError('Disallowed output script')
        reply = self.message or ' '.join(sentence.text for sentence in self.sentences)
        if reply:
            validate_reply_language(reply, self.response_language)
        return self


class FinalDecision(Decision):
    outcome: Literal['answered', 'social', 'clarification', 'refused']


class AnswerValidationError(ValueError):
    """Application failure, not evidence that the course lacks an answer."""


def pack(service: AnswerService, rankings: list[list[dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    # Whole passages, round-robin across queries. The byte limit is a resource
    # budget, not a confidence threshold or an answerability heuristic.
    evidence: dict[str, dict[str, Any]] = {}
    remaining = 4000
    for rank in range(10):
        for hits in rankings:
            if rank >= len(hits):
                continue
            hit = hits[rank]
            eligible = ((service.content_policy == 'supplied' and not service.allow_prepared
                         and supplied_content_eligible(hit))
                or (service.content_policy == 'reviewed' and hit.get('review_status') == 'reviewed'
                    and hit.get('publication_eligible') and hit.get('reviewed_by')
                    and hit.get('review_reference') and hit.get('safety') == 'ordinary')
                or (service.allow_prepared and prepared_fact_eligible(hit)))
            if not eligible or hit['passage_id'] in evidence or len(evidence) >= 10:
                continue
            size = len(hit['canonical_text'].encode())
            if size <= remaining:
                evidence[hit['passage_id']] = hit
                remaining -= size
    return evidence


async def run_answer(service: AnswerService, question: str, history: list[dict[str, str]], *,
                     context: TurnContext | None = None, pending_question: str | None = None) -> TextAnswer:
    context = context or TurnContext('local-text', uuid4().hex, 0, 'local', asyncio.Event())
    trace = PipelineLog(service.log_path).turn(context, service.index_version, 'text')
    work = cancelled = None
    try:
        check_cancelled(context)
        work = asyncio.create_task(_answer(service, question, history, context, trace, pending_question))
        cancelled = asyncio.create_task(context.cancelled.wait())
        async with asyncio.timeout(100):
            await asyncio.wait({work, cancelled}, return_when=asyncio.FIRST_COMPLETED)
            check_cancelled(context)
            result = await work
        trace.finish(result.outcome)
        return result
    except asyncio.CancelledError as exc:
        trace.fail(exc, cancelled=True)
        raise
    except Exception as exc:
        trace.fail(exc)
        raise
    finally:
        tasks = [task for task in (work, cancelled) if task is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _answer(service: AnswerService, question: str, history: list[dict[str, str]],
                  context: TurnContext, trace: TurnTrace, pending_question: str | None) -> TextAnswer:
    trace.stage('input_validation')
    question = question.strip()
    if not question or len(question) > 2000:
        raise ValueError('Question must contain 1–2000 characters')
    history = history[-4:]
    while history and sum(len(str(turn).encode()) for turn in history) > 8000:
        history = history[1:]
    trace.stage('cache_retrieval')
    cached = (await asyncio.to_thread(service.cached_search, question, 10)) if service.cached_search else []
    check_cancelled(context)
    evidence = pack(service, [cached])
    source = 'lesson_cache'
    if not evidence:
        trace.stage('initial_corpus_retrieval')
        evidence = pack(service, [await asyncio.to_thread(service.search, question, 10)])
        check_cancelled(context)
        source = 'full_corpus'
    trace.write('retrieval.result', source=source, evidence_ids=list(evidence))
    models: list[str] = []
    for phase in range(2):
        check_cancelled(context)
        trace.stage('answer_generation')
        schema = Decision if phase == 0 else FinalDecision
        payload = dict(question=question, history=history, retrieval_allowed=phase == 0,
                       pending_question=pending_question,
                       evidence_scope=source, passages=[
                           dict(id=p['passage_id'], text=p['canonical_text']) for p in evidence.values()])
        trace.write('model.request', answering_call=phase + 1)
        response = await service.router.generate_once(
            TURN_RULES + ANSWER_LANGUAGE_POLICY,
            payload, schema.model_json_schema())
        models.append(response.model)
        check_cancelled(context)
        trace.stage('output_validation')
        decision = schema.model_validate(response.data)
        trace.write('model.outcome', outcome=decision.outcome, model=response.model, answering_calls=phase + 1)
        if decision.outcome == 'retrieve':
            trace.stage('followup_corpus_retrieval')
            queries = list(dict.fromkeys(decision.queries))
            # Application-bound whole-course port; the model cannot change scope.
            rankings = await asyncio.gather(*(asyncio.to_thread(service.search, query, 10) for query in queries))
            check_cancelled(context)
            fresh = pack(service, rankings)
            # New evidence gets the context budget before previous cache hits.
            evidence = pack(service, [list(fresh.values()) + list(evidence.values())])
            source = 'full_corpus_followup'
            trace.write('retrieval.result', source=source, query_count=len(queries), evidence_ids=list(evidence))
            continue
        if decision.outcome == 'refused':
            refusal = (REFUSAL if decision.response_language == 'ur' else
                'The available course material does not support an answer to this question. Please ask your instructor.')
            return TextAnswer(outcome='refused', text=refusal, models=models)
        if decision.outcome in {'social', 'clarification'}:
            return TextAnswer(outcome=decision.outcome, text=decision.message or '', models=models)
        for sentence in decision.sentences:
            for citation in sentence.citations:
                cited = evidence.get(citation.passage_id)
                if cited is None or not citation.quote.strip() or citation.quote not in cited['canonical_text']:
                    raise AnswerValidationError('invalid_citation')
        # Integrity only. This does not establish semantic entailment, and no
        # separate LLM judge or self-reported confidence is used as proof.
        ids = list(dict.fromkeys(c.passage_id for s in decision.sentences for c in s.citations))
        return TextAnswer(outcome='answered', text=' '.join(s.text for s in decision.sentences),
                          sentences=decision.sentences, models=models, evidence_ids=ids)
    raise AnswerValidationError('answering_budget_exhausted')
