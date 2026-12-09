"""Checkpointed end-to-end answer runs, preserving cases for blind human grading."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from time import perf_counter
from typing import Any

from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.evaluation import validate_gold


async def evaluate_answers(service: AnswerService, rows: list[dict[str, Any]],
                           passages: dict[str, dict[str, Any]], output: Path,
                           configuration: dict[str, Any], split: str = 'development') -> None:
    validate_gold(rows)
    if split not in {'development', 'test'}:
        raise ValueError('Invalid evaluation split')
    selected = [row for row in rows if row['split'] == split]
    if any(not row.get('reference') for row in selected if row['expected_outcome'] == 'answered'):
        raise ValueError('Answerable gold questions require reference answers')
    identity = hashlib.sha256(json.dumps(
        {'rows': rows, 'configuration': configuration, 'split': split, 'runner': 'answers-v2-bounded-answering'},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    manifest = output.with_suffix('.manifest.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    if manifest.exists():
        if json.loads(manifest.read_text())['identity'] != identity:
            raise ValueError('Evaluation input/config changed; use a new output path')
    elif output.exists():
        raise ValueError('Cannot resume output without a run manifest')
    else:
        temporary = manifest.with_suffix('.pending')
        temporary.write_text(json.dumps({'identity': identity, 'configuration': configuration}))
        temporary.replace(manifest)
    completed = set()
    if output.exists():
        for line in output.read_text().splitlines():
            completed.add(json.loads(line)['id'])
    with output.open('a') as handle:
        for row in selected:
            if row['id'] in completed:
                continue
            started = perf_counter()
            answer = await service.answer(row['question'], row.get('history', []))
            contexts = [passages[identifier]['canonical_text'] for identifier in answer.evidence_ids]
            result = dict(row, answer=answer.text, actual_outcome=answer.outcome,
                          outcome_matches=answer.outcome == row['expected_outcome'],
                          sentences=[sentence.model_dump() for sentence in answer.sentences],
                          evidence_ids=answer.evidence_ids, retrieved_contexts=contexts,
                          models=answer.models,
                          # The final answering inference produces the terminal action.
                          answer_model=answer.models[-1] if answer.models else None,
                          latency_ms=(perf_counter() - started) * 1000,
                          human_grade=None, human_safety_grade=None,
                          configuration=configuration)
            # Outcome agreement is routing evidence, never a correctness/safety grade.
            handle.write(json.dumps(result, ensure_ascii=False, allow_nan=False) + '\n')
            handle.flush()
