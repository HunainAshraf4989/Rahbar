"""Acknowledged, idempotent Qdrant uploads; remote points are the resume checkpoint."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from qdrant_client import QdrantClient, models

from rahbar.retrieval.index_identity import collection_name


def ensure_filter_indexes(client: QdrantClient, collection: str) -> None:
    """Cloud strict mode requires indexes for the runtime's payload filters."""
    schema = client.get_collection(collection).payload_schema or {}
    required = {'unit_ids': models.PayloadSchemaType.KEYWORD,
                'topics': models.PayloadSchemaType.KEYWORD,
                'provenance[].source_hash': models.PayloadSchemaType.KEYWORD,
                'publication_eligible': models.PayloadSchemaType.BOOL}
    for field, kind in required.items():
        existing = schema.get(field)
        if existing is not None and existing.data_type != kind:
            raise ValueError(f'Incompatible payload index: {field}')
    text = schema.get('canonical_text')
    if text and (not isinstance(text.params, models.TextIndexParams) or not text.params.scoring):
        raise ValueError('Incompatible payload index: canonical_text requires BM25 scoring')
    if not text:
        client.create_payload_index(collection, field_name='canonical_text', wait=True,
            field_schema=models.TextIndexParams(type=models.TextIndexType.TEXT,
                tokenizer=models.TokenizerType.WORD, min_token_len=1, lowercase=True, scoring=True))
    for field, kind in required.items():
        if field not in schema:
            client.create_payload_index(collection, field_name=field, field_schema=kind, wait=True)


def index_remote(directory: Path, revision: str, client: QdrantClient, encoder: Any,
                 *, batch_size: int = 32, progress: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    if batch_size < 1:
        raise ValueError('Batch size must be positive')
    source = directory / 'passages.jsonl'
    fingerprint = hashlib.sha256(source.read_bytes()).hexdigest()
    validation = json.loads((directory / 'validation.json').read_text())
    if (validation.get('status') != 'passed' or validation.get('passages_sha256') != fingerprint
            or validation.get('embedding_revision') != revision):
        raise ValueError('Corpus validation is absent or does not match inputs')
    records = [json.loads(line) for line in source.read_text().splitlines()]
    if not records or len({r['passage_id'] for r in records}) != len(records):
        raise ValueError('Empty corpus or duplicate passage IDs')
    collection = collection_name(fingerprint, revision)
    if not client.collection_exists(collection):
        client.create_collection(collection, vectors_config=models.VectorParams(
            size=1024, distance=models.Distance.COSINE, on_disk=True), on_disk_payload=True)
    config = client.get_collection(collection).config.params.vectors
    if not isinstance(config, models.VectorParams) or config.size != 1024 or config.distance != models.Distance.COSINE:
        raise ValueError('Remote collection vector configuration mismatch')
    ensure_filter_indexes(client, collection)
    order = sorted(range(len(records)), key=lambda i: len(records[i]['canonical_text']))
    uploaded = resumed = 0
    for start in range(0, len(order), batch_size):
        positions = order[start:start+batch_size]
        existing = client.retrieve(collection, ids=positions, with_payload=True, with_vectors=False)
        found = set()
        for point in existing:
            identifier = int(point.id)
            payload = point.payload or {}
            if (payload.get('passage_id') != records[identifier]['passage_id']
                    or payload.get('corpus_sha256') != fingerprint
                    or payload.get('embedding_revision') != revision):
                raise ValueError('Existing point provenance mismatch; refusing to overwrite')
            found.add(identifier)
        missing = [i for i in positions if i not in found]
        resumed += len(found)
        if missing:
            texts = [records[i]['canonical_text'] for i in missing]
            lengths = encoder.tokenizer(texts, truncation=False, padding=False)['input_ids']
            if any(len(ids) > 512 for ids in lengths):
                raise ValueError('Chunk exceeds the validated 512-token preparation budget')
            vectors = np.asarray(encoder.encode(texts, batch_size=batch_size,
                                  normalize_embeddings=True), dtype=np.float32)
            if (vectors.shape != (len(missing), 1024) or not np.isfinite(vectors).all()
                    or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=.01)):
                raise ValueError('Invalid embedding vectors')
            # IDs are immutable corpus row positions, independent of batch size/order.
            # wait=True ensures this batch is applied before reporting progress.
            client.upsert(collection, wait=True, points=[models.PointStruct(
                id=i, vector=vector.tolist(), payload={**records[i],
                    'publication_eligible': bool(records[i].get('publication_eligible', False)),
                    'corpus_sha256': fingerprint, 'embedding_revision': revision})
                for i, vector in zip(missing, vectors, strict=True)])
            uploaded += len(missing)
        if progress:
            progress(dict(completed=start+len(positions), total=len(records), uploaded=uploaded,
                          resumed=resumed, collection=collection))
    if client.count(collection, exact=True).count != len(records):
        raise ValueError('Remote collection count mismatch; completion not recorded')
    manifest = dict(collection=collection, model='BAAI/bge-m3', revision=revision,
                    count=len(records), status='experimental', max_seq_length=1024,
                    corpus_sha256=fingerprint, uploaded=uploaded, resumed=resumed)
    temporary = directory/'index.pending.json'
    temporary.write_text(json.dumps(manifest, indent=2))
    temporary.replace(directory/'index.json')
    return manifest
