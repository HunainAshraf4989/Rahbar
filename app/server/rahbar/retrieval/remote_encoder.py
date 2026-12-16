"""One query per request to Cloudflare Workers AI or the pinned encoder Space."""

import httpx
import numpy as np
from numpy.typing import NDArray

from rahbar.config import EmbeddingSettings
from rahbar.retrieval.native_index import REVISION

MODEL = "@cf/baai/bge-m3"


class RemoteEncoder:
    def __init__(self, settings: EmbeddingSettings):
        self.settings = settings

    def encode(self, question: str, *, normalize_embeddings: bool) -> NDArray[np.float32]:
        if not normalize_embeddings:
            raise ValueError("Course retrieval requires normalized embeddings")
        settings = self.settings
        if settings.cloudflare:
            url = settings.url
            headers = {"Authorization": f"Bearer {settings.key}"}
            payload = {"model": MODEL, "input": question}
        else:
            url = settings.url + "/embed"
            headers = {"X-Rahbar-Key": settings.key}
            payload = {"text": question}
        try:
            response = httpx.post(url, json=payload, headers=headers,
                                  timeout=httpx.Timeout(30, connect=5), follow_redirects=False)
            response.raise_for_status()
            body = response.json()
            if settings.cloudflare:
                if body["model"] != MODEL or len(body["data"]) != 1:
                    raise ValueError
                vector = np.asarray(body["data"][0]["embedding"])
            else:
                if body["revision"] != REVISION:
                    raise ValueError
                vector = np.asarray(body["vector"])
            if vector.shape != (1024,) or vector.dtype.kind not in "fi":
                raise ValueError
            # Workers AI returns slightly rounded vectors. Restore unit length for cosine search.
            norm = np.linalg.norm(vector)
            if not np.isfinite(norm) or not np.isclose(norm, 1.0, atol=0.01 if settings.cloudflare else 1e-5):
                raise ValueError
            return (vector / norm if settings.cloudflare else vector).astype(np.float32)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError):
            raise RuntimeError("Course embedding service unavailable or incompatible") from None
