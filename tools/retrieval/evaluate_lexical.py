"""Run the full-corpus BM25 ablation before dense indexing is available."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from rahbar.retrieval.corpus import normalize
from rahbar.retrieval.evaluation import score, validate_gold
from rank_bm25 import BM25Okapi

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('corpus', type=Path)
parser.add_argument('gold', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--split', choices=['development', 'test'], default='development')
args = parser.parse_args()
rows = [json.loads(line) for line in args.gold.read_text().splitlines()]
validate_gold(rows)
records = [json.loads(line) for line in args.corpus.read_text().splitlines()]


def tokenize(text):
    import re
    return re.findall(r'[^\W_]+', normalize(text).casefold())


index = BM25Okapi([tokenize(row['canonical_text']) for row in records])
identity = hashlib.sha256(args.corpus.read_bytes()).hexdigest()
args.output.parent.mkdir(parents=True, exist_ok=True)
with args.output.open('x') as output:
    for row in rows:
        if row['split'] != args.split:
            continue
        started = perf_counter()
        scores = index.get_scores(tokenize(row['question']))
        positions = [int(i) for i in np.argsort(-scores, kind='stable') if scores[i] > 0][:10]
        ids = [records[i]['passage_id'] for i in positions]
        result = dict(id=row['id'], family_id=row['family_id'], language=row['language'],
                      category=row['category'], mode='bm25', query_strategy='raw_question_ablation',
                      split=args.split, collection='lexical_'+identity[:24], corpus_sha256=identity,
                      retrieved_ids=ids, latency_ms=(perf_counter()-started)*1000)
        if row['expected_outcome'] == 'answered':
            result['at_5'] = score(ids, row['evidence_groups'], 5)
            result['at_10'] = score(ids, row['evidence_groups'], 10)
        output.write(json.dumps(result, ensure_ascii=False)+'\n')
        output.flush()
