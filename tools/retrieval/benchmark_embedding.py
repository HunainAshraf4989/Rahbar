"""Measure CPU batching/thread choices on representative prepared chunks."""
import argparse
import json
import statistics
from pathlib import Path
from time import perf_counter

import torch
from sentence_transformers import SentenceTransformer

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--revision', required=True)
args = parser.parse_args()
rows = [json.loads(line) for line in (args.directory/'passages.jsonl').read_text().splitlines()]
rows.sort(key=lambda row: len(row['canonical_text']))
# Sample across the observed length range, not just easy short passages.
texts = [rows[round(i * (len(rows)-1) / 31)]['canonical_text'] for i in range(32)]
model = SentenceTransformer('BAAI/bge-m3', revision=args.revision, device='cpu')
model.max_seq_length = 1024
measurements = []
for threads in (2, 4, 8):
    torch.set_num_threads(threads)
    model.encode(texts[:2], batch_size=2, normalize_embeddings=True)
    for batch in (8, 16):
        timings = []
        for _ in range(2):
            start = perf_counter()
            model.encode(texts, batch_size=batch, normalize_embeddings=True)
            timings.append(perf_counter()-start)
        measurements.append(dict(threads=threads, batch_size=batch,
            seconds=timings, passages_per_second=len(texts)/statistics.median(timings)))
        args.output.write_text(json.dumps(dict(status='running', measurements=measurements), indent=2))
best = max(measurements, key=lambda row: row['passages_per_second'])
args.output.write_text(json.dumps(dict(status='complete', sample_size=len(texts),
    revision=args.revision, device='cpu', measurements=measurements, selected=best,
    limitation='Single-host throughput diagnostic, two repeats per configuration; not a latency SLA.'), indent=2))
print(json.dumps(best))
