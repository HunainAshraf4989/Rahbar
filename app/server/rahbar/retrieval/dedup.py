"""Conservative exact deduplication and bounded near-duplicate review candidates."""
from __future__ import annotations

import hashlib
import heapq
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Any

from rahbar.retrieval.corpus import normalize


def exact_deduplicate(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    unique: dict[str, dict[str, Any]] = {}
    aliases: dict[str, str] = {}
    for original in records:
        # Preserve case: mA and MA must not become the same specification.
        key = normalize(original['canonical_text'])
        if key not in unique:
            unique[key] = dict(original)
            for field in ('provenance', 'topics', 'unit_ids', 'track_ids', 'chunk_origins', 'review_flags'):
                unique[key][field] = list(original.get(field, []))
        else:
            target = unique[key]
            aliases[original['passage_id']] = target['passage_id']
            for field in ('provenance', 'topics', 'unit_ids', 'track_ids', 'chunk_origins', 'review_flags'):
                for value in original.get(field, []):
                    if value not in target[field]:
                        target[field].append(value)
            # A merged derived record requires a fresh review.
            target['review_status'], target['publication_eligible'] = 'draft', False
    for row in unique.values():
        row['mapping_status'] = 'mapped' if row.get('unit_ids') else 'unresolved'
    return list(unique.values()), aliases


def critical_signature(text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    text = re.sub(r'https?://\S+', '', text)
    numbers = tuple(sorted(re.findall(r'\b\d+(?:\.\d+)?\s*(?:[a-zA-ZΩ%]+)?', text)))
    negations = tuple(sorted(re.findall(r"\b(?:not|never|no|without|cannot|نہیں|نہ)\b|n't", text.casefold())))
    return numbers, negations


def boundary_only_difference(first: str, second: str) -> bool:
    """Different excerpt extents are not contradictory specifications."""
    a, b = first.split(), second.split()
    for tag, i, j, k, end in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        if tag == 'replace':
            return False
        if not ((i == 0 and k == 0) or (j == len(a) and end == len(b))):
            return False
    return True


def near_duplicate_candidates(records: list[dict[str, Any]], *, threshold: float = .85,
                              bucket_limit: int = 100) -> dict[str, Any]:
    if not 0 < threshold <= 1 or bucket_limit < 1:
        raise ValueError('Invalid candidate bounds')

    @lru_cache(maxsize=1024)
    def shingles(index: int) -> frozenset[int]:
        words = re.findall(r'[^\W_]+', records[index]['canonical_text'].casefold())
        return frozenset(int.from_bytes(hashlib.blake2b(' '.join(words[i:i+5]).encode(),
                        digest_size=8).digest(), 'big') for i in range(max(0, len(words)-4)))

    buckets: dict[int, list[int]] = defaultdict(list)
    pairs = []
    saturated = 0
    for i, row in enumerate(records):
        current = shingles(i)
        if len(current) < 16:
            continue
        anchors = heapq.nsmallest(8, current)
        votes: Counter[int] = Counter()
        for anchor in anchors:
            votes.update(buckets[anchor])
        for other, count in votes.items():
            if count < 2:
                continue
            prior = records[other]
            # Preserve independent source context and intentional within-source overlap.
            if set(row.get('topics', [])) != set(prior.get('topics', [])):
                continue
            parents = {o['parent_passage_id'] for o in row.get('chunk_origins', [])}
            prior_parents = {o['parent_passage_id'] for o in prior.get('chunk_origins', [])}
            if parents & prior_parents:
                continue
            previous = shingles(other)
            if min(len(previous), len(current)) / max(len(previous), len(current)) < threshold:
                continue
            similarity = len(current & previous) / len(current | previous)
            if similarity >= threshold:
                disposition = 'near_duplicate_review'
                if critical_signature(prior['canonical_text']) != critical_signature(row['canonical_text']):
                    disposition = ('overlapping_excerpt_review' if boundary_only_difference(
                        prior['canonical_text'], row['canonical_text']) else 'quarantine_detail_mismatch')
                pairs.append(dict(passage_ids=[prior['passage_id'], row['passage_id']],
                                  shingle_jaccard=similarity, disposition=disposition))
        for anchor in anchors:
            if len(buckets[anchor]) < bucket_limit:
                buckets[anchor].append(i)
            else:
                saturated += 1
    return dict(pairs=pairs, saturated_anchor_insertions=saturated,
                method='bottom8_five_word_shingles_two_shared_anchors', threshold=threshold,
                limitation='Approximate candidate search; capped common anchors can miss pairs. Similarity is not factual equivalence.')
