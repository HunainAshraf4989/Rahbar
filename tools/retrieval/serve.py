"""Serve the experimental text API on loopback; requires a verified free-tier project."""
import argparse
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from rahbar.config import load_qdrant_settings, load_retrieval_settings, load_supabase_settings
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.api import create_text_app
from rahbar.retrieval.gemini import GeminiRouter
from rahbar.retrieval.hybrid import HybridIndex
from rahbar.retrieval.lesson_cache import LessonEvidenceCache
from rahbar.retrieval.memory_sessions import MemoryTextSessions
from rahbar.retrieval.postgres import PostgresTextSessions
from rahbar.retrieval.sessions import TextSessions

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('--project-root', type=Path, required=True)
parser.add_argument('--revision', required=True)
parser.add_argument('--free-tier-confirmed', action='store_true', required=True)
parser.add_argument('--port', type=int, default=8010)
parser.add_argument('--url')
parser.add_argument('--content-policy', choices=['supplied', 'prepared-facts', 'reviewed'], default='supplied')
parser.add_argument('--storage', choices=['memory','sqlite','postgres'], default='memory')
parser.add_argument('--lesson-unit', help='Server-selected curriculum unit to prefetch into volatile source cache')
args = parser.parse_args()
settings = load_retrieval_settings(args.project_root)
qdrant = load_qdrant_settings(args.project_root or Path.cwd(), args.url)
index = HybridIndex(args.directory, args.revision, qdrant.url or None, api_key=qdrant.api_key or None)
cache = LessonEvidenceCache(index, args.lesson_unit) if args.lesson_unit else None
if cache is not None:
    cache.warm()
client = httpx.AsyncClient()
service = AnswerService(GeminiRouter(client, settings.gemini_api_key, list(settings.models)),
                        lambda q, k: index.search(q, k, reviewed_only=args.content_policy == 'reviewed',
                            prepared_only=args.content_policy == 'prepared-facts'),
                        allow_prepared=args.content_policy == 'prepared-facts',
                        content_policy='supplied' if args.content_policy == 'supplied' else 'reviewed',
                        cached_search=cache.search if cache is not None else None,
                        index_version=index.collection,
                        log_path=args.project_root/'.cache/logs/retrieval.jsonl')
store = (PostgresTextSessions(load_supabase_settings(args.project_root).database_url)
         if args.storage == 'postgres' else TextSessions(args.directory/'text-sessions.sqlite')
         if args.storage == 'sqlite' else MemoryTextSessions())
app = create_text_app(service, store, index.collection)

@asynccontextmanager
async def lifespan(app):
    try:
        yield
    finally:
        await client.aclose()
        index.client.close()

app.router.lifespan_context = lifespan
uvicorn.run(app, host='127.0.0.1', port=args.port)
