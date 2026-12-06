"""Independently validate prepared index inputs before embedding or export."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from rahbar.retrieval.chunking import content_flags
from rahbar.retrieval.corpus import digest
from transformers import AutoTokenizer

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('inventory', type=Path)
parser.add_argument('--revision', required=True)
args = parser.parse_args()
tokenizer = AutoTokenizer.from_pretrained('BAAI/bge-m3', revision=args.revision)
known = {json.loads(line)['sha256'] for line in args.inventory.read_text().splitlines()}
seen = set()
lengths = []
issues = Counter()
mapped = 0
for line in (args.directory/'passages.jsonl').open():
    row = json.loads(line)
    identifier = row['passage_id']
    if identifier in seen:
        issues['duplicate_id'] += 1
    seen.add(identifier)
    if digest(row['canonical_text']) != identifier:
        issues['content_hash_mismatch'] += 1
    if not row.get('provenance') or any(p['source_hash'] not in known for p in row['provenance']):
        issues['invalid_provenance'] += 1
    if content_flags(row, row['canonical_text']) or row.get('publication_eligible'):
        issues['unresolved_flags_or_unexpected_publication'] += 1
    if (row.get('mapping_status') == 'mapped') != bool(row.get('unit_ids')):
        issues['mapping_status_mismatch'] += 1
    if not row.get('chunk_origins'):
        issues['missing_chunk_origins'] += 1
    length = len(tokenizer(row['canonical_text'], truncation=False)['input_ids'])
    lengths.append(length)
    mapped += bool(row.get('unit_ids'))
    if length > 512:
        issues['exceeds_token_budget'] += 1
lengths.sort()
if not lengths:
    issues['empty_corpus'] += 1
summary = dict(status='passed' if not issues else 'failed', issues=dict(issues), passages=len(lengths),
    mapped=mapped, unmapped=len(lengths)-mapped, max_tokens=max(lengths, default=0),
    median_tokens=lengths[len(lengths)//2] if lengths else 0,
    p95_tokens=lengths[min(len(lengths)-1, int(len(lengths)*.95))] if lengths else 0,
    embedding_revision=args.revision,
    passages_sha256=hashlib.sha256((args.directory/'passages.jsonl').read_bytes()).hexdigest())
(args.directory/'validation.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
if issues:
    raise SystemExit(1)
