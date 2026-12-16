import json
from unittest.mock import Mock

import httpx
import numpy as np
import pytest
from rahbar.config import EmbeddingSettings, load_embedding_settings
from rahbar.retrieval.native_index import REVISION
from rahbar.retrieval.remote_encoder import RemoteEncoder

KEY = "x" * 32
URL = "https://example.hf.space"
VECTOR = [1.0] + [0.0] * 1023


@pytest.mark.parametrize("url,key", [
    ("", KEY), ("http://example.com", KEY), ("https://example.com/path", KEY),
    ("https://other@host", KEY), ("https://host?token=x", KEY), (URL, ""),
    (URL, "short"), (URL, KEY + "\n"),
])
def test_requires_safe_settings(tmp_path, monkeypatch, url, key):
    monkeypatch.setenv("RAHBAR_EMBEDDING_URL", url)
    monkeypatch.setenv("RAHBAR_EMBEDDING_KEY", key)
    with pytest.raises(ValueError):
        load_embedding_settings(tmp_path)


def test_space_request(tmp_path, monkeypatch):
    monkeypatch.setenv("RAHBAR_EMBEDDING_URL", URL + "/")
    monkeypatch.setenv("RAHBAR_EMBEDDING_KEY", KEY)
    settings = load_embedding_settings(tmp_path)
    assert KEY not in repr(settings)
    request = httpx.Request("POST", URL + "/embed")
    post = Mock(return_value=httpx.Response(200, request=request,
                json={"revision": REVISION, "vector": VECTOR}))
    monkeypatch.setattr(httpx, "post", post)
    vector = RemoteEncoder(settings).encode("ریلے", normalize_embeddings=True)
    assert vector.dtype == np.float32 and vector.tolist() == VECTOR
    assert post.call_args.args == (URL + "/embed",)
    assert post.call_args.kwargs["json"] == {"text": "ریلے"}
    assert post.call_args.kwargs["headers"] == {"X-Rahbar-Key": KEY}
    assert not post.call_args.kwargs["follow_redirects"]


@pytest.mark.parametrize("status,body", [
    (200, {"revision": "other", "vector": VECTOR}),
    (200, {"revision": REVISION, "vector": [0.] * 1024}),
    (200, {"revision": REVISION, "vector": [1.]}),
    (200, {"revision": REVISION, "vector": [float("nan")] * 1024}),
    (200, {"revision": REVISION, "vector": [VECTOR]}),
    (200, {}), (200, None), (302, {}), (401, {}), (503, {}),
])
def test_rejects_bad_responses(monkeypatch, status, body):
    response = httpx.Response(status, request=httpx.Request("POST", URL),
                              content=json.dumps(body) if body else b"invalid")
    monkeypatch.setattr(httpx, "post", Mock(return_value=response))
    with pytest.raises(RuntimeError, match="embedding service"):
        RemoteEncoder(EmbeddingSettings(URL, KEY)).encode("relay", normalize_embeddings=True)


def test_timeout_is_sanitized(monkeypatch):
    monkeypatch.setattr(httpx, "post", Mock(side_effect=httpx.ReadTimeout(KEY)))
    with pytest.raises(RuntimeError) as exc:
        RemoteEncoder(EmbeddingSettings(URL, KEY)).encode("relay", normalize_embeddings=True)
    assert KEY not in str(exc.value)


def test_cloudflare_normalizes_and_pins_model(tmp_path, monkeypatch):
    monkeypatch.delenv("RAHBAR_EMBEDDING_URL", raising=False)
    monkeypatch.delenv("RAHBAR_EMBEDDING_KEY", raising=False)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a" * 32)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", KEY)
    settings = load_embedding_settings(tmp_path)
    assert KEY not in repr(settings)
    url = "https://api.cloudflare.com/client/v4/accounts/" + "a" * 32 + "/ai/v1/embeddings"
    request = httpx.Request("POST", url)
    body = {"model": "@cf/baai/bge-m3", "data": [{"embedding": [1.00028] + VECTOR[1:]}]}
    post = Mock(return_value=httpx.Response(200, request=request, json=body))
    monkeypatch.setattr(httpx, "post", post)
    encoder = RemoteEncoder(settings)
    assert encoder.encode("relay", normalize_embeddings=True).tolist() == VECTOR
    assert post.call_args.args == (url,)
    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer " + KEY}
    assert post.call_args.kwargs["json"] == {"model": "@cf/baai/bge-m3", "input": "relay"}
    for invalid in ({"model": "other"}, {"data": []}, {"data": [{"embedding": [0.] * 1024}]}):
        post.return_value = httpx.Response(200, request=request, json={**body, **invalid})
        with pytest.raises(RuntimeError):
            encoder.encode("relay", normalize_embeddings=True)
