"""Deterministic retrieval metrics; gold families must not cross data splits."""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter
from typing import Any

from rahbar.retrieval.answer import retrieval_queries


async def evaluate_retrieval(index: Any, rows: list[dict[str, Any]], output: Path,
                             configuration: dict[str, Any], *, planner: Any = None,
                             split: str = 'development', pace_seconds: float = 0) -> None:
    """Resume exact runs and persist successful plans before remote retrieval."""
    validate_gold(rows)
    if split not in {'development', 'test'}:
        raise ValueError('Invalid evaluation split')
    if not math.isfinite(pace_seconds) or pace_seconds < 0:
        raise ValueError('Pacing must be finite and nonnegative')
    selected = {row['id']: row for row in rows if row['split'] == split}
    identity = hashlib.sha256(json.dumps(dict(rows=rows, configuration=configuration,
        split=split, planned=planner is not None, runner='retrieval-v3-record-invalid-plans'),
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    manifest = output.with_suffix('.manifest.json')
    plans_path = output.with_suffix('.plans.jsonl')
    output.parent.mkdir(parents=True, exist_ok=True)
    if manifest.exists():
        if json.loads(manifest.read_text())['identity'] != identity:
            raise ValueError('Evaluation input/config changed; use a new output path')
    elif output.exists() or plans_path.exists():
        raise ValueError('Cannot resume output without a run manifest')
    else:
        pending = manifest.with_suffix('.pending')
        pending.write_text(json.dumps(dict(identity=identity, configuration=configuration)))
        pending.replace(manifest)

    def read_checkpoint(path: Path) -> dict[str, Any]:
        saved: dict[str, Any] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                row = json.loads(line)
                if row['id'] not in selected or row['id'] in saved:
                    raise ValueError('Unexpected or duplicate checkpoint ID')
                saved[row['id']] = row
        return saved

    completed, plans = read_checkpoint(output), read_checkpoint(plans_path)
    with output.open('a') as handle:
        for identifier, row in selected.items():
            if identifier in completed:
                continue
            reused_plan = identifier in plans
            if planner is not None and not reused_plan and pace_seconds:
                await asyncio.sleep(pace_seconds)
            started = perf_counter()
            if reused_plan:
                planned = plans[identifier]
            else:
                queries, model, clarification = [row['question']], None, False
                plan = None
                planning_error = None
                if planner is not None:
                    try:
                        plan, model = await planner.plan(row['question'], row.get('history', []))
                        clarification = bool(plan.clarification)
                        queries = retrieval_queries(row['question'], plan, has_history=bool(row.get('history')))
                    except ValueError:
                        planning_error = 'invalid_plan'
                        queries = []
                    except RuntimeError as exc:
                        if str(exc) != 'Invalid Gemini structured response':
                            raise
                        planning_error = 'invalid_structured_response'
                        queries = []
                planned = dict(id=identifier, queries=queries, planner_model=model,
                               clarification=clarification, planning_error=planning_error)
                if planner is not None:
                    planned['reference_candidates'] = getattr(plan, 'reference_candidates', [])
                    planned['uses_history'] = getattr(plan, 'uses_history', None)
                if planner is not None:
                    with plans_path.open('a') as checkpoint:
                        checkpoint.write(json.dumps(planned, ensure_ascii=False) + '\n')
                        checkpoint.flush()
            results = [] if planned['clarification'] else [
                index.search(query, 10, mode=configuration['mode']) for query in planned['queries']]
            ids = list(dict.fromkeys(hit['passage_id'] for rank in range(10)
                       for hits in results for hit in hits[rank:rank+1]))[:10]
            result = dict(planned, family_id=row['family_id'], language=row['language'],
                category=row.get('category'), split=split, retrieved_ids=ids,
                latency_ms=(perf_counter()-started)*1000, plan_reused=reused_plan,
                latency_scope='retrieval_only_cached_plan' if reused_plan else 'full_query',
                collection=index.collection, mode=configuration['mode'],
                embedding_revision=configuration['embedding_revision'],
                query_strategy='runtime_planner' if planner is not None else 'raw_question_ablation')
            if row['expected_outcome'] == 'answered':
                result['at_5'] = score(ids, row['evidence_groups'], 5)
                result['at_10'] = score(ids, row['evidence_groups'], 10)
            handle.write(json.dumps(result, ensure_ascii=False, allow_nan=False) + '\n')
            handle.flush()


def validate_gold(rows: list[dict[str, Any]]) -> None:
    families: dict[str, str] = {}
    ids: set[str] = set()
    for row in rows:
        if row['id'] in ids:
            raise ValueError('Duplicate question ID')
        ids.add(row['id'])
        if row['split'] not in {'development', 'test'}:
            raise ValueError('Invalid split')
        previous = families.setdefault(row['family_id'], row['split'])
        if previous != row['split']:
            raise ValueError('Scenario family leaks across splits')
        if row.get('review_status') != 'reviewed' or not (row.get('reviewers') or row.get('review_reference')):
            raise ValueError('Gold questions require recorded validation')
        if row['expected_outcome'] == 'answered' and not row['evidence_groups']:
            raise ValueError('Answerable question has no gold evidence')


def score(retrieved: list[str], groups: list[list[str]], k: int = 10) -> dict[str, float]:
    if not groups or any(not group for group in groups):
        raise ValueError('Recall requires nonempty evidence groups')
    ranking = list(dict.fromkeys(retrieved))[:k]
    relevant = set().union(*(set(group) for group in groups))
    covered = [bool(set(group).intersection(ranking)) for group in groups]
    # Recall is fact-group based; nDCG uses binary passage relevance.
    first = next((rank for rank, identifier in enumerate(ranking, 1)
                  if identifier in relevant), 0)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(relevant), k)))
    dcg = sum(1 / math.log2(i + 2) for i, identifier in enumerate(ranking)
              if identifier in relevant)
    return {'recall': sum(covered) / len(covered), 'complete_evidence': float(all(covered)),
            'mrr': 1 / first if first else 0., 'ndcg': min(dcg / ideal, 1.)}
