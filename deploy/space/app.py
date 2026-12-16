"""CPU-only query encoder. Only the health check is public."""

import os
import secrets
from contextlib import asynccontextmanager
from threading import Lock

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

REVISION = "5617a9f61b028005a4858fdac845db406aefb181"


def load_model():
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("BAAI/bge-m3", revision=REVISION, device="cpu")
    model.max_seq_length = 1024
    return model


@asynccontextmanager
async def lifespan(app):
    key = os.environ.get("RAHBAR_EMBEDDING_KEY", "")
    if len(key) < 32 or not key.isascii() or not key.isprintable() or key != key.strip():
        raise ValueError("Invalid RAHBAR_EMBEDDING_KEY")
    app.state.key = key
    app.state.model = load_model()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
lock = Lock()


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=16384)


@app.get("/health/live")
def health():
    return {"status": "ok", "revision": REVISION}


@app.post("/embed")
def embed(query: Query, x_rahbar_key: str = Header(default="")):
    if not x_rahbar_key.isascii() or not secrets.compare_digest(x_rahbar_key, app.state.key):
        raise HTTPException(401, "Unauthorized")
    if not query.text.strip():
        raise HTTPException(422, "Empty query")
    with lock:
        vector = app.state.model.encode(query.text, normalize_embeddings=True)
    return {"revision": REVISION, "vector": vector.tolist()}
