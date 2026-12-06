import threading
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from rahbar.retrieval.lesson_cache import LessonEvidenceCache


def index():
    records = [dict(passage_id=str(i),canonical_text=text,unit_ids=[unit],review_status='draft',
        provenance=[dict(location='source',source_hash='hash')]) for i,text,unit in [
            (0,'A relay switches electrical current.','u'),
            (1,'A fuse protects a circuit.','u'),
            (2,'A wiper clears a windscreen.','other')]]
    return SimpleNamespace(collection='release-1',revision='embedding-1',records=records,
        search_lock=threading.Lock(),encoder=SimpleNamespace(encode=Mock(return_value=np.array([1.,0.]))),
        client=SimpleNamespace(retrieve=Mock(return_value=[
            SimpleNamespace(id=0,vector=[1.,0.]),SimpleNamespace(id=1,vector=[0.,1.])]),
            query_points=Mock(side_effect=AssertionError('cache search must remain local'))))


def test_warm_reuses_vectors_and_local_search_preserves_source_metadata():
    source = index()
    cache = LessonEvidenceCache(source,'u',max_chunks=2)
    assert cache.warm() == 2
    source.encoder.encode.assert_not_called()
    source.client.retrieve.assert_called_once_with('release-1',ids=[0,1],with_vectors=True,with_payload=False)
    assert cache.search('relay current')[0]['passage_id'] == '0'
    assert len(source.client.retrieve.call_args_list) == 1
    hit = cache.search('relay')[0]
    assert hit['review_status'] == 'draft'
    hit['provenance'][0]['location'] = 'changed'
    assert cache.search('relay')[0]['provenance'][0]['location'] == 'source'
    source.client.query_points.assert_not_called()


def test_expiry_release_change_and_empty_unit_never_reuse_stale_evidence():
    source = index()
    cache = LessonEvidenceCache(source,'u')
    cache.warm()
    cache.expires = 0
    assert cache.search('relay') == []
    source.encoder.encode.assert_not_called()
    source.collection = 'new-release'
    with pytest.raises(ValueError,match='release mismatch'):
        cache.search('relay')
    assert not cache.rows
    empty = LessonEvidenceCache(source,'missing')
    assert empty.warm() == 0 and empty.search('q') == []


def test_cache_limit_and_missing_vectors_are_explicitly_partial():
    source = index()
    source.client.retrieve.return_value = [SimpleNamespace(id=0,vector=[float('nan'),0.])]
    cache = LessonEvidenceCache(source,'u',max_chunks=1)
    assert cache.warm() == 0 and cache.search('q') == []
    assert source.client.retrieve.call_args.kwargs['ids'] == [0]
