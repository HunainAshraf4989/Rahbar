"""Source-preserving token windows and explicit content withholding decisions."""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from rahbar.retrieval.corpus import digest, normalize


def clean_noise(text: str) -> tuple[str, list[str]]:
    changes = []
    cleaned = re.sub(r'\[(?:music|applause|laughter|inaudible)\]', ' ', text, flags=re.I)
    if cleaned != text:
        changes.append('caption_markers_removed')
    # Only standalone promotional sentences; never strip arbitrary technical clauses.
    cleaned, count = re.subn(
        r'(?i)(?:^|(?<=[.!?]))\s*(?:please )?(?:like and subscribe|subscribe to (?:our|my|the) channel)(?:[.!](?=\s|$)|\s*$)',
        ' ', cleaned)
    if count:
        changes.append('standalone_promotion_removed')
    return normalize(cleaned), changes


def content_flags(row: dict[str, Any], text: str) -> list[str]:
    flags = list(row.get('review_flags', []))
    if re.search(r'could not retrieve a transcript|youtube is blocking requests|transcripts? (?:are |is )?disabled|no transcripts were found|error fetching transcript|youtube[_-]transcript[_-]api|working around ip bans|blocked by youtube', text, re.I):
        flags.append('source_acquisition_error')
    if re.search(r'predetermined current threshold|melts instantly|always blows immediately', text, re.I):
        flags.append('oversimplified_fuse_trip_claim')
    # Local answers identifying only wire colours depend on an absent diagram.
    if re.search(r'\b(?:red|yellow|black|green|blue) wire\b', text, re.I) and re.search(
            r'\b(?:the circuit|this circuit|the diagram|this diagram)\b', text, re.I):
        flags.append('unresolved_circuit_context')
    if re.search(r'\b(?:this diagram|this figure|shown above|shown below|these terminals)\b', text, re.I):
        flags.append('missing_visual_or_terminal_context')
    return sorted(set(flags))


def chunk_record(row: dict[str, Any], tokenizer: Any, *, target: int = 512,
                 overlap: int = 64, context_limit: int = 192) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not 0 < overlap < target // 2:
        raise ValueError('Overlap must be positive and below half the target')
    text, changes = clean_noise(row['canonical_text'])
    flags = content_flags(row, text)
    review = dict(parent_passage_id=row['passage_id'], cleaning=changes, review_flags=flags)
    if not text or flags:
        return [], dict(review, disposition='quarantined', reason='empty_or_unresolved_content')
    topics = [normalize(t) for t in row.get('topics', []) if normalize(t)]
    # Multiple deduplicated source topics can be different contexts; never pick one silently.
    prefix = f"Source topic: {topics[0]}\n" if len(topics) == 1 else ''
    is_qa = any('/qa_pairs/' in p.get('location', '') for p in row.get('provenance', []))
    question = re.match(r'^(.+?[?؟])\s*(.+)$', text) if is_qa else None
    body = text
    if question:
        prefix += question[1] + '\n'
        body = question[2]
    prefix_tokens = len(tokenizer(prefix, add_special_tokens=False)['input_ids'])
    if prefix_tokens > context_limit:
        return [], dict(review, disposition='quarantined', reason='context_exceeds_budget')
    budget = target - prefix_tokens - tokenizer.num_special_tokens_to_add(pair=False)
    if budget <= overlap:
        raise ValueError('Context leaves insufficient chunk capacity')
    encoded = tokenizer(body, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    offsets = encoded['offset_mapping']
    chunks: list[dict[str, Any]] = []
    start = 0
    while start < len(offsets):
        end = min(start + budget, len(offsets))
        # Prefer sentence boundaries in the final quarter of each window.
        if end < len(offsets):
            for candidate in range(end, start + 3 * budget // 4, -1):
                if body[offsets[candidate - 1][1]-1:offsets[candidate - 1][1]] in '.!?۔؟':
                    end = candidate
                    break
        fragment = body[offsets[start][0]:offsets[end-1][1]]
        canonical = prefix + fragment
        if len(tokenizer(canonical, truncation=False)['input_ids']) > target:
            # Boundary tokenization may differ when the prefix joins a fragment.
            while end > start + overlap and len(tokenizer(canonical)['input_ids']) > target:
                end -= 1
                fragment = body[offsets[start][0]:offsets[end-1][1]]
                canonical = prefix + fragment
            if len(tokenizer(canonical)['input_ids']) > target:
                raise ValueError('Unable to produce a bounded chunk')
        chunks.append(dict(row, passage_id=digest(canonical), canonical_text=canonical,
                           parent_passage_id=row['passage_id'], review_status='draft',
                           publication_eligible=False, review_flags=[], cleaning=changes,
                           chunk_version='token-window-v1', chunk_index=len(chunks),
                           body_token_start=start, body_token_end=end,
                           body_char_start=offsets[start][0], body_char_end=offsets[end-1][1]))
        if end == len(offsets):
            break
        start = end - overlap
    return chunks, dict(review, disposition='chunked', chunks=len(chunks))


def flag_answer_variants(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Withhold differing answers to the same question/topic pending adjudication.

    This is deliberately a review gate, not a claim that every variant is wrong.
    Separate topics remain separate: identical generic questions may refer to
    different circuits and must not be merged into one answer.
    """
    groups: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in records:
        if not any('/qa_pairs/' in p.get('location', '') for p in row.get('provenance', [])):
            continue
        match = re.match(r'^(.+?[?؟])\s*(.+)$', row['canonical_text'])
        if match:
            for topic in row.get('topics', []):
                groups[(normalize(topic).casefold(), normalize(match[1]).casefold())][
                    normalize(match[2]).casefold()].add(row['passage_id'])
    flagged = {identifier for variants in groups.values() if len(variants) > 1
               for identifiers in variants.values() for identifier in identifiers}
    return [dict(row, review_flags=sorted(set(row.get('review_flags', [])) |
                 ({'unresolved_answer_variants'} if row['passage_id'] in flagged else set())))
            for row in records]


def apply_content_decisions(records: list[dict[str, Any]], decisions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply traceable exclusions; corrections must be separately sourced records."""
    known = {row['passage_id'] for row in records}
    by_id = {row['passage_id']: row for row in decisions}
    if len(by_id) != len(decisions) or set(by_id) - known:
        raise ValueError('Duplicate or unknown content decision')
    allowed = {'exclude_incorrect', 'quarantine_conflict', 'quarantine_context',
               'quarantine_simplification'}
    for decision in decisions:
        if (decision.get('disposition') not in allowed or not decision.get('reason')
                or not decision.get('source_reference')
                or decision.get('reviewer_type') not in {'human', 'AI'}):
            raise ValueError('Content decisions require disposition, evidence, reason and reviewer type')
    return [dict(row, review_flags=sorted(set(row.get('review_flags', [])) |
                 ({by_id[row['passage_id']]['disposition']} if row['passage_id'] in by_id else set())),
                 content_decision=by_id.get(row['passage_id'])) for row in records]
