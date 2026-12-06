"""Verify a completed remote notebook build and attach the local retrieval service."""
import argparse
import hashlib
import json
from pathlib import Path

from qdrant_client import QdrantClient
from rahbar.config import load_qdrant_settings
from rahbar.retrieval.index_identity import collection_name
from rahbar.retrieval.remote_index import ensure_filter_indexes

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('--project-root', type=Path, required=True)
parser.add_argument('--revision', required=True)
parser.add_argument('--ensure-filter-indexes', action='store_true',
                    help='Create missing course/review filter indexes for Qdrant Cloud strict mode')
args = parser.parse_args()
settings = load_qdrant_settings(args.project_root)
if not settings.url or not settings.api_key:
    raise ValueError('Configure Qdrant URL and API key in central configuration')
source = args.directory/'passages.jsonl'
fingerprint = hashlib.sha256(source.read_bytes()).hexdigest()
rows = [json.loads(line) for line in source.read_text().splitlines()]
validation = json.loads((args.directory/'validation.json').read_text())
if validation.get('status') != 'passed' or validation.get('passages_sha256') != fingerprint:
    raise ValueError('Local corpus validation mismatch')
collection = collection_name(fingerprint, args.revision)
client = QdrantClient(url=settings.url, api_key=settings.api_key, timeout=60)
try:
    if client.count(collection, exact=True).count != len(rows):
        raise ValueError('Remote collection is incomplete or contains extra points')
    for start in range(0, len(rows), 256):
        ids = list(range(start, min(start+256, len(rows))))
        points = client.retrieve(collection, ids=ids,
                                 with_payload=['passage_id', 'corpus_sha256', 'embedding_revision'],
                                 with_vectors=False)
        if {int(p.id) for p in points} != set(ids):
            raise ValueError('Missing remote points')
        for point in points:
            payload = point.payload or {}
            if (payload.get('passage_id') != rows[int(point.id)]['passage_id']
                    or payload.get('corpus_sha256') != fingerprint
                    or payload.get('embedding_revision') != args.revision):
                raise ValueError('Remote point provenance mismatch')
    if args.ensure_filter_indexes:
        ensure_filter_indexes(client, collection)
    manifest = dict(collection=collection, model='BAAI/bge-m3', revision=args.revision,
                    count=len(rows), status='experimental', max_seq_length=1024,
                    corpus_sha256=fingerprint)
    pending = args.directory/'index.pending.json'
    pending.write_text(json.dumps(manifest, indent=2))
    pending.replace(args.directory/'index.json')
    print(json.dumps({'verified_points': len(rows), 'collection': collection}))
finally:
    client.close()
