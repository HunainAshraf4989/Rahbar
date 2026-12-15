"""Qdrant ranks both sources. No question encoder download or corpus files."""
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from qdrant_client import QdrantClient, models
from rahbar.retrieval.native_index import (
    COLLECTION,
    CORPUS,
    COUNT,
    REVISION,
    SOURCE,
    NativeIndex,
    NativeLessonScope,
    validate_collection,
)


def point(i, text="A relay", unit="relay", **fields):
    return models.PointStruct(id=i, vector=[1., 0.] if i != 1 else [0., 1.], payload={
        "passage_id": str(i), "canonical_text": text, "unit_ids": [unit],
        "provenance": [{"source_hash": "hash", "location": "page"}],
        "corpus_sha256": CORPUS, "embedding_revision": REVISION, **fields,
    })


@pytest.fixture
def encoder():
    return SimpleNamespace(encode=Mock(return_value=np.array([1., 0.])))


def test_real_bm25_fusion_and_lesson_isolation(encoder):
    client = QdrantClient(":memory:")
    try:
        client.create_collection(COLLECTION, vectors_config=models.VectorParams(
            size=2, distance=models.Distance.COSINE))
        client.create_payload_index(COLLECTION, "canonical_text", field_schema=models.TextIndexParams(
            type="text", tokenizer="word", scoring=True))
        client.upsert(COLLECTION, points=[
            point(0, "electromagnetic switch"), point(1, "relay coil"),
            point(2, "relay coil", "other"), point(3, "relay coil", review_status="withheld"),
        ])
        index = NativeIndex(client, encoder)
        lesson = NativeLessonScope(index, ("relay",), 30)
        assert lesson.warm() == 2
        encoder.encode.assert_not_called()
        hits = lesson.search("relay")
        assert [h["passage_id"] for h in hits] == ["1", "0"]
        assert hits[0]["rrf_score"] == pytest.approx(1/61 + 1/62)
        assert "2" in {h["passage_id"] for h in index.search("relay")}
        lesson.expires = 0
        assert lesson.search("relay") == []
    finally:
        client.close()


def test_single_request_and_release_validation(encoder):
    client = Mock()
    index = NativeIndex(client, encoder)
    scope = models.Filter(must=[models.HasIdCondition(has_id=[7])])
    client.query_points.return_value.points = [SimpleNamespace(payload=point(7).payload, score=.03)]
    assert index.search("  relay   coil  ", scope=scope)[0]["passage_id"] == "7"
    encoder.encode.assert_called_once_with("relay coil", normalize_embeddings=True)
    client.query_points.assert_called_once()
    args = client.query_points.call_args.kwargs
    dense, lexical = args["prefetch"]
    assert dense.filter == lexical.filter == scope
    assert dense.limit == lexical.limit == 30
    assert dense.query == [1., 0.] and lexical.using == "canonical_text"
    assert lexical.query.text.query == "relay coil"
    assert args["query"].rrf.k == 61 and args["limit"] == 10
    assert not args["with_vectors"]
    client.query_points.return_value.points[0].payload["corpus_sha256"] = "wrong"
    with pytest.raises(ValueError, match="course release"):
        index.search("relay")
    assert index.search("  ") == []


def test_lesson_facets_intersect_source_and_normalized_topic(encoder):
    client = Mock()
    index = NativeIndex(client, encoder)
    client.facet.side_effect = [
        SimpleNamespace(hits=[SimpleNamespace(value="Relay (Practical)"), SimpleNamespace(value="Fuse")]),
        SimpleNamespace(hits=[SimpleNamespace(value="u")]),
        SimpleNamespace(hits=[]),
    ]
    assert index.lesson_units({"relay"}, "hash") == ("u",)
    source, topic = client.facet.call_args.kwargs["facet_filter"].must
    assert source.key == SOURCE and source.match.value == "hash"
    assert topic.key == "topics" and topic.match.any == ["Relay (Practical)"]
    assert index.lesson_units({"unknown"}, "hash") == ()


def test_startup_rejects_missing_scoring_wrong_revision_and_count():
    client = Mock()
    info = client.get_collection.return_value
    info.config.params.vectors = models.VectorParams(size=1024, distance=models.Distance.COSINE)
    info.payload_schema = {key: SimpleNamespace(data_type="keyword")
                           for key in (SOURCE, "topics", "unit_ids")}
    text = models.TextIndexParams(type="text", scoring=True)
    info.payload_schema["canonical_text"] = SimpleNamespace(params=text)
    client.count.return_value.count = COUNT
    client.retrieve.return_value = [point(0), point(COUNT - 1)]
    validate_collection(client)
    client.count.return_value.count -= 1
    with pytest.raises(ValueError, match="Incomplete"):
        validate_collection(client)
    client.count.return_value.count = COUNT
    client.retrieve.return_value = [point(0), point(COUNT - 1, embedding_revision="stale")]
    with pytest.raises(ValueError, match="course release"):
        validate_collection(client)
    text.scoring = False
    with pytest.raises(ValueError, match="BM25"):
        validate_collection(client)


def test_qdrant_failure_is_not_an_empty_ranking(encoder):
    from qdrant_client.http.exceptions import UnexpectedResponse

    client = Mock()
    index = NativeIndex(client, encoder)
    client.query_points.side_effect = UnexpectedResponse(503, "offline", b"private", None)
    with pytest.raises(RuntimeError, match="Qdrant course retrieval unavailable"):
        index.search("relay")
    client.facet.side_effect = UnexpectedResponse(503, "offline", b"private", None)
    with pytest.raises(ValueError, match="Qdrant lesson metadata unavailable"):
        index.lesson_units({"relay"}, "hash")


def test_warm_pages_past_ineligible_hits_and_replaces_previous_scope(encoder):
    client = Mock()
    client.scroll.side_effect = [
        ([point(0, review_status="withheld")], 1),
        ([point(1)], None),
        ([point(7)], None),
    ]
    lesson = NativeLessonScope(NativeIndex(client, encoder), ("relay",), 30)
    assert lesson.warm() == 1 and lesson.ids == [1]
    assert client.scroll.call_args.kwargs["offset"] == 1
    assert lesson.warm() == 1 and lesson.ids == [7]
