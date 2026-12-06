"""Shared identity for local querying and notebook indexing."""
import hashlib


def collection_name(corpus_sha256: str, revision: str) -> str:
    return 'rahbar_' + hashlib.sha256(
        (corpus_sha256 + revision + ':maxlen1024:normalized:cosine:v1').encode()).hexdigest()[:24]
