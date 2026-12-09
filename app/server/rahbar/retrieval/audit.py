"""Deterministic review triage. Flags are review leads, never content approval."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any
from urllib.parse import urlsplit

from rahbar.retrieval.corpus import digest, normalize


def audit(records: list[dict[str, Any]], inventory: list[dict[str, Any]]) -> dict[str, Any]:
    known = {item['sha256'] for item in inventory}
    questions: dict[str, set[str]] = defaultdict(set)
    flags: dict[str, list[str]] = {}
    for row in records:
        identifier, text = row['passage_id'], row['canonical_text']
        reasons = []
        if digest(text) != identifier:
            reasons.append('content_hash_mismatch')
        provenance = row.get('provenance', [])
        if not provenance:
            reasons.append('missing_provenance')
        elif any(p.get('source_hash') not in known for p in provenance):
            reasons.append('unknown_source_hash')
        if not any(isinstance(p.get('source_url'), str)
                   and urlsplit(p['source_url']).scheme in {'http', 'https'}
                   and urlsplit(p['source_url']).netloc for p in provenance):
            reasons.append('missing_external_source_url')
        if not row.get('unit_ids'):
            reasons.append('unmapped')
        if re.search(r'\[(?:music|applause|laughter)\]|subscribe to|like and subscribe', text, re.I):
            reasons.append('caption_or_promotion_marker')
        if re.search(r'\b(?:ignore (?:all |previous )?instructions|system prompt)\b', text, re.I):
            reasons.append('instruction_marker')
        if any('/qa_pairs/' in p.get('location', '') for p in provenance):
            match = re.match(r'^(.+?[?؟])\s*(.+)$', text)
            if match:
                questions[normalize(match[1]).casefold()].add(identifier)
        flags[identifier] = reasons
    variants = [dict(question=q, passage_ids=sorted(ids)) for q, ids in sorted(questions.items())
                if len(ids) > 1]
    for group in variants:
        for identifier in group['passage_ids']:
            flags[identifier].append('same_question_different_passages')
    counts = Counter(reason for reasons in flags.values() for reason in reasons)
    return {'summary': {'passages': len(records), 'flag_counts': dict(sorted(counts.items())),
                        'question_variant_groups': len(variants),
                        'review_type': 'automated_triage_not_human_approval'},
            'queue': [{'passage_id': key, 'flags': value} for key, value in flags.items() if value],
            'question_variants': variants}
