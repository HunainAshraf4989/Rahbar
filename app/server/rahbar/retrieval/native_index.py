"""Read-only course retrieval. The deployed release is pinned independently of local files."""
from __future__ import annotations

import threading
from time import monotonic
from typing import Any

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ApiException

from rahbar.retrieval.content_policy import supplied_content_eligible
from rahbar.retrieval.corpus import normalize
from rahbar.retrieval.index_identity import collection_name
from rahbar.retrieval.mapping import mapping_key

CORPUS = "c2bc06a8871fbf265a464989a63635623db331dc35e653b05b5b6eedf8698bdf"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
COUNT = 75873
COLLECTION = collection_name(CORPUS, REVISION)
SOURCE = "provenance[].source_hash"


def checked_payload(point: Any) -> dict[str, Any]:
    payload = point.payload or {}
    if (payload.get("corpus_sha256") != CORPUS or payload.get("embedding_revision") != REVISION
            or not payload.get("passage_id") or not payload.get("canonical_text")):
        raise ValueError("Qdrant passage does not match the course release")
    return payload


def validate_collection(client: QdrantClient) -> None:
    info = client.get_collection(COLLECTION)
    vectors = info.config.params.vectors
    if (not isinstance(vectors, models.VectorParams) or vectors.size != 1024
            or vectors.distance != models.Distance.COSINE
            or client.count(COLLECTION, exact=True).count != COUNT):
        raise ValueError("Incomplete or incompatible Qdrant course collection")
    schema = info.payload_schema or {}
    for key in (SOURCE, "topics", "unit_ids"):
        if key not in schema or schema[key].data_type != models.PayloadSchemaType.KEYWORD:
            raise ValueError(f"Missing Qdrant keyword index on {key}")
    text = schema.get("canonical_text")
    if not text or not isinstance(text.params, models.TextIndexParams) or not text.params.scoring:
        raise ValueError("Qdrant BM25 scoring required on canonical_text")
    sample = client.retrieve(COLLECTION, ids=[0, COUNT - 1], with_vectors=False)
    if {point.id for point in sample} != {0, COUNT - 1}:
        raise ValueError("Missing course boundary points")
    for point in sample:
        checked_payload(point)


class NativeIndex:
    collection = COLLECTION
    revision = REVISION

    def __init__(self, client: QdrantClient, encoder: Any):
        self.client = client
        self.encoder = encoder
        self.search_lock = threading.Lock()

    def search(self, question: str, k: int = 10, *,
               scope: models.Filter | None = None) -> list[dict[str, Any]]:
        if not 1 <= k <= 100:
            raise ValueError("Invalid retrieval limit")
        question = normalize(question)
        if not question:
            return []
        with self.search_lock:
            vector = self.encoder.encode(question, normalize_embeddings=True)
        lexical = models.TextQuery(text=models.TextQueryInput(
            query=question, scoring=models.Bm25Scoring(bm25=models.Bm25Params(k=1.5, b=0.75))))
        # Qdrant starts at rank zero. 61 + rank0 equals the previous 60 + rank1.
        try:
            result = self.client.query_points(
                self.collection,
                prefetch=[models.Prefetch(query=vector.tolist(), limit=30, filter=scope),
                          models.Prefetch(query=lexical, using="canonical_text", limit=30, filter=scope)],
                query=models.RrfQuery(rrf=models.Rrf(k=61)), limit=k,
                with_payload=True, with_vectors=False,
            )
        except ApiException:
            raise RuntimeError("Qdrant course retrieval unavailable") from None
        return [dict(checked_payload(point), rrf_score=point.score) for point in result.points]

    def lesson_units(self, topics: set[str], source_hash: str) -> tuple[str, ...]:
        """Use the same normalized topic and exact source join as the corpus builder."""
        source = models.FieldCondition(key=SOURCE, match=models.MatchValue(value=source_hash))
        keys = {mapping_key(t) for t in topics}
        names = [name for name in self._values("topics", [source]) if mapping_key(name) in keys]
        if not names:
            return ()
        topic = models.FieldCondition(key="topics", match=models.MatchAny(any=names))
        return tuple(sorted(self._values("unit_ids", [source, topic])))

    def _values(self, key: str, filters: list[models.Condition]) -> list[str]:
        try:
            result = self.client.facet(self.collection, key, facet_filter=models.Filter(must=filters),
                                       limit=1000, exact=True)
        except ApiException:
            raise ValueError("Qdrant lesson metadata unavailable") from None
        if len(result.hits) == 1000:
            raise ValueError(f"Lesson {key} facet may be truncated")
        return [str(hit.value) for hit in result.hits]


class NativeLessonScope:
    """Cache only eligible point IDs. Qdrant ranks both branches inside this scope."""
    def __init__(self, index: NativeIndex, units: tuple[str, ...], ttl_seconds: float):
        self.index, self.units, self.ttl_seconds = index, units, ttl_seconds
        self.collection, self.revision = index.collection, index.revision
        self.ids: list[int] = []
        self.expires = 0.

    def warm(self) -> int:
        scope = models.Filter(must=[models.FieldCondition(
            key="unit_ids", match=models.MatchAny(any=list(self.units)))])
        # Numeric point IDs preserve the original corpus order and 128-passage window.
        cursor = None
        ids: list[int] = []
        while len(ids) < 128:
            points, cursor = self.index.client.scroll(
                self.collection, scroll_filter=scope, limit=128, offset=cursor,
                with_vectors=False, with_payload=True)
            for point in points:
                if supplied_content_eligible(checked_payload(point)):
                    ids.append(int(point.id))
                    if len(ids) == 128:
                        break
            if cursor is None:
                break
        self.ids = ids
        self.expires = monotonic() + self.ttl_seconds
        return len(self.ids)

    def search(self, question: str, k: int = 10) -> list[dict[str, Any]]:
        if not self.ids or monotonic() >= self.expires:
            return []
        return self.index.search(question, k, scope=models.Filter(
            must=[models.HasIdCondition(has_id=list(self.ids))]))
