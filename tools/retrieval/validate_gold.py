"""Validate the 300-question gold set against its exact prepared corpus."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from rahbar.retrieval.corpus import normalize
from rahbar.retrieval.evaluation import validate_gold

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('gold', type=Path)
parser.add_argument('corpus', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
rows = [json.loads(line) for line in args.gold.read_text().splitlines()]
validate_gold(rows)
passages = {r['passage_id']: r for r in (json.loads(line) for line in args.corpus.read_text().splitlines())}
families = defaultdict(list)
source_splits = {}
scenarios = set()
for row in rows:
    families[row['family_id']].append(row)
    key = (normalize(row['question']), json.dumps(row.get('history', []), sort_keys=True, ensure_ascii=False))
    if key in scenarios:
        raise ValueError(f"Duplicate question/history scenario: {row['id']}")
    scenarios.add(key)
    for kind in ['source_topics', 'source_urls']:
        for source in row.get(kind, []):
            previous = source_splits.setdefault((kind, source), row['split'])
            if previous != row['split']:
                raise ValueError(f'Source crosses splits: {kind}')
    groups = row['evidence_groups']
    if row['category'] == 'cross_topic' and len(groups) < 2:
        raise ValueError('Cross-topic scenario needs at least two evidence groups')
    for group in groups:
        for identifier in group:
            if identifier not in passages:
                raise ValueError('Evidence is absent from prepared corpus')
            quote = row['reference_quotes'].get(identifier)
            if not quote or quote not in passages[identifier]['canonical_text']:
                raise ValueError('Invalid evidence quote')
    if row['expected_outcome'] != 'answered' and groups:
        raise ValueError('Refusal/clarification case must not claim answer evidence')
for family in families.values():
    if len(family) != 3 or {row['language'] for row in family} != {'en', 'ur', 'mixed'}:
        raise ValueError('Each family requires exactly three language variants')
    if len({row['expected_outcome'] for row in family}) != 1:
        raise ValueError('Translated outcomes differ')
if len(rows) != 300 or Counter(row['split'] for row in rows) != {'development': 150, 'test': 150}:
    raise ValueError('Expected 300 questions with balanced development/test splits')
report = dict(status='passed', questions=len(rows), families=len(families),
              languages=dict(Counter(row['language'] for row in rows)),
              splits=dict(Counter(row['split'] for row in rows)),
              categories=dict(Counter(row['category'] for row in rows)),
              outcomes=dict(Counter(row['expected_outcome'] for row in rows)),
              source_topics=sum(kind=='source_topics' for kind, _ in source_splits),
              source_urls=sum(kind=='source_urls' for kind, _ in source_splits),
              gold_sha256=hashlib.sha256(args.gold.read_bytes()).hexdigest(),
              corpus_sha256=hashlib.sha256(args.corpus.read_bytes()).hexdigest())
args.output.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
