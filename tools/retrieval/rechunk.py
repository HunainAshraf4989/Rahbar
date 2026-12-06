"""Build a new versioned index input; never mutate the active index or raw sources."""
import argparse
import hashlib
import json
from pathlib import Path

from rahbar.retrieval import chunking
from rahbar.retrieval.chunking import apply_content_decisions, chunk_record, flag_answer_variants
from transformers import AutoTokenizer

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--revision', required=True)
parser.add_argument('--decisions', type=Path, help='Evidence-backed content exclusion JSONL')
args = parser.parse_args()
tokenizer = AutoTokenizer.from_pretrained('BAAI/bge-m3', revision=args.revision)
args.output.mkdir(parents=True, exist_ok=False)
counts = dict(parents=0, chunks=0, quarantined=0, cleaned=0)
unique = {}
records = flag_answer_variants([json.loads(line) for line in (args.source/'passages.jsonl').read_text().splitlines()])
if args.decisions:
    records = apply_content_decisions(records, [json.loads(line) for line in args.decisions.read_text().splitlines()])
with (args.output/'passages.jsonl').open('w') as output, (args.output/'decisions.jsonl').open('w') as decisions:
    for row in records:
        chunks, decision = chunk_record(row, tokenizer)
        counts['parents'] += 1
        counts['chunks'] += len(chunks)
        counts['quarantined'] += decision['disposition'] == 'quarantined'
        counts['cleaned'] += bool(decision['cleaning'])
        for chunk in chunks:
            key = chunk['passage_id']
            origin = {k: chunk[k] for k in ('parent_passage_id', 'chunk_index', 'body_token_start',
                       'body_token_end', 'body_char_start', 'body_char_end')}
            if key not in unique:
                unique[key] = dict(chunk, chunk_origins=[origin])
            else:
                previous = unique[key]
                previous['chunk_origins'].append(origin)
                for field in ('provenance', 'topics', 'unit_ids', 'track_ids'):
                    for value in chunk.get(field, []):
                        if value not in previous.setdefault(field, []):
                            previous[field].append(value)
        decisions.write(json.dumps(decision, ensure_ascii=False)+'\n')
    for chunk in unique.values():
        output.write(json.dumps(chunk, ensure_ascii=False)+'\n')
manifest = dict(counts, unique_chunks=len(unique), status='experimental', target_tokens=512, overlap_tokens=64,
                context_max_tokens=192, embedding_revision=args.revision,
                source_sha256=hashlib.sha256((args.source/'passages.jsonl').read_bytes()).hexdigest(),
                output_sha256=hashlib.sha256((args.output/'passages.jsonl').read_bytes()).hexdigest(),
                rules_sha256=hashlib.sha256(Path(chunking.__file__).read_bytes()).hexdigest(),
                content_decisions_sha256=hashlib.sha256(args.decisions.read_bytes()).hexdigest() if args.decisions else None)
(args.output/'preparation.json').write_text(json.dumps(manifest, indent=2))
print(json.dumps(manifest))
