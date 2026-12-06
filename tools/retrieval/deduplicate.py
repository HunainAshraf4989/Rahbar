"""Prepare a deduplicated corpus with aliases and quarantined detail-mismatch candidates."""
import argparse
import hashlib
import json
from pathlib import Path

from rahbar.retrieval import chunking, dedup
from rahbar.retrieval.chunking import content_flags
from rahbar.retrieval.dedup import exact_deduplicate, near_duplicate_candidates

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--parents', type=Path, required=True, help='Whole-record passages.jsonl for source-level checks')
args = parser.parse_args()
records = [json.loads(line) for line in (args.source/'passages.jsonl').read_text().splitlines()]
parent_flags = {}
for line in args.parents.open():
    parent = json.loads(line)
    flags = content_flags(parent, parent['canonical_text'])
    if flags:
        parent_flags[parent['passage_id']] = flags
source_quarantine = []
eligible = []
for row in records:
    flags = {flag for origin in row.get('chunk_origins', [])
             for flag in parent_flags.get(origin['parent_passage_id'], [])} | set(content_flags(row, row['canonical_text']))
    if flags:
        source_quarantine.append(dict(row, review_flags=sorted(flags), publication_eligible=False))
    else:
        eligible.append(row)
rows, aliases = exact_deduplicate(eligible)
report = near_duplicate_candidates(rows)
withheld = {identifier for pair in report['pairs'] if pair['disposition'] == 'quarantine_detail_mismatch'
            for identifier in pair['passage_ids']}
args.output.mkdir(parents=True, exist_ok=False)
for filename, items in [('passages', [r for r in rows if r['passage_id'] not in withheld]),
                        ('quarantined', source_quarantine + [dict(r, review_flags=sorted(set(r.get('review_flags', [])) |
                          {'near_duplicate_detail_mismatch'}), publication_eligible=False) for r in rows
                          if r['passage_id'] in withheld]), ('near-duplicate-pairs', report.pop('pairs'))]:
    with (args.output/f'{filename}.jsonl').open('w') as handle:
        for row in items:
            handle.write(json.dumps(row, ensure_ascii=False)+'\n')
(args.output/'aliases.json').write_text(json.dumps(aliases, indent=2))
summary = dict(input_passages=len(records), exact_duplicates_merged=len(aliases),
               quarantined_source_content=len(source_quarantine),
               quarantined_detail_mismatch=len(withheld), retained=len(rows)-len(withheld),
               rules_sha256={module.__name__: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                             for module in (chunking, dedup)},
               near_duplicate_search=report, status='experimental_not_human_reviewed',
               parent_source_sha256=hashlib.sha256(args.parents.read_bytes()).hexdigest(),
               source_sha256=hashlib.sha256((args.source/'passages.jsonl').read_bytes()).hexdigest(),
               output_sha256=hashlib.sha256((args.output/'passages.jsonl').read_bytes()).hexdigest())
(args.output/'deduplication.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
