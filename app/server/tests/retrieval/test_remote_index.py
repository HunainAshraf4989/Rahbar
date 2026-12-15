import hashlib
import json
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from qdrant_client import QdrantClient, models
from rahbar.config import load_qdrant_settings
from rahbar.retrieval.remote_index import ensure_filter_indexes, index_remote


def test_cloud_filter_indexes_are_created_once_and_conflicts_rejected():
    client = Mock()
    schema = {}
    client.get_collection.return_value = SimpleNamespace(payload_schema=schema)
    def create(collection, *, field_name, field_schema, wait):
        assert collection == 'fixture' and wait is True
        if field_name == 'canonical_text':
            assert field_schema.scoring and field_schema.tokenizer == 'word'
            schema[field_name] = SimpleNamespace(params=field_schema)
        else:
            schema[field_name] = SimpleNamespace(data_type=field_schema)
    client.create_payload_index.side_effect = create
    ensure_filter_indexes(client, 'fixture')
    assert schema['unit_ids'].data_type == models.PayloadSchemaType.KEYWORD
    assert schema['publication_eligible'].data_type == models.PayloadSchemaType.BOOL
    ensure_filter_indexes(client, 'fixture')
    assert client.create_payload_index.call_count == 5
    assert schema['topics'].data_type == schema['provenance[].source_hash'].data_type == 'keyword'
    schema['canonical_text'].params.scoring = False
    with pytest.raises(ValueError, match='requires BM25'):
        ensure_filter_indexes(client, 'fixture')
    schema['unit_ids'].data_type = models.PayloadSchemaType.INTEGER
    with pytest.raises(ValueError, match='Incompatible payload index'):
        ensure_filter_indexes(client, 'fixture')
    assert client.create_payload_index.call_count == 5


class Encoder:
    def __init__(self):
        self.encoded = []
    def tokenizer(self, texts, **kwargs):
        return {'input_ids': [[1] * len(text.split()) for text in texts]}
    def encode(self, texts, **kwargs):
        self.encoded.extend(texts)
        result = np.zeros((len(texts), 1024), dtype=np.float32)
        result[:, 0] = 1
        return result


def fixture(directory):
    rows = [dict(passage_id=str(i), canonical_text='relay ' * (i+1)) for i in range(5)]
    source = directory/'passages.jsonl'
    source.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    (directory/'validation.json').write_text(json.dumps(dict(status='passed',
        passages_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), embedding_revision='fixture')))


def test_remote_resume_after_lost_ack_does_not_reembed_completed_points(tmp_path):
    fixture(tmp_path)
    encoder = Encoder()
    with closing(QdrantClient(':memory:')) as client:
        original = client.upsert
        def lost_ack(*args, **kwargs):
            assert kwargs['wait'] is True
            original(*args, **kwargs)
            raise ConnectionError('simulated runtime loss after applied batch')
        client.upsert = lost_ack
        with pytest.raises(ConnectionError):
            index_remote(tmp_path, 'fixture', client, encoder, batch_size=2)
        assert not (tmp_path/'index.json').exists()
        client.upsert = original
        result = index_remote(tmp_path, 'fixture', client, encoder, batch_size=3)
        assert result['resumed'] == 2
        assert result['uploaded'] == 3
        assert len(encoder.encoded) == 5
        assert index_remote(tmp_path, 'fixture', client, encoder)['resumed'] == 5
        source = tmp_path/'passages.jsonl'
        source.write_text(source.read_text()+'\n')
        with pytest.raises(ValueError, match='validation'):
            index_remote(tmp_path, 'fixture', client, encoder)


def test_remote_credentials_cannot_be_redirected(tmp_path, monkeypatch):
    monkeypatch.setenv('RAHBAR_QDRANT_URL', 'https://cluster.example')
    monkeypatch.setenv('RAHBAR_QDRANT_API_KEY', 'secret-fixture')
    assert 'secret-fixture' not in repr(load_qdrant_settings(tmp_path))
    with pytest.raises(ValueError, match='override'):
        load_qdrant_settings(tmp_path, 'https://different.example')
