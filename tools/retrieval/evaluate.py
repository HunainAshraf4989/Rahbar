"""Evaluate reviewed retrieval gold; optionally use the runtime conversation planner."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path

import httpx
from rahbar.config import load_qdrant_settings, load_retrieval_settings
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.evaluation import evaluate_retrieval, validate_gold
from rahbar.retrieval.gemini import GeminiRouter, QuotaExhausted
from rahbar.retrieval.hybrid import HybridIndex

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('gold', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--revision', required=True)
parser.add_argument('--split', choices=['development', 'test'], default='development')
parser.add_argument('--url')
parser.add_argument('--mode', choices=['hybrid', 'dense', 'bm25'], default='hybrid')
parser.add_argument('--planned', action='store_true', help='Use runtime follow-up and facet planning')
parser.add_argument('--project-root', type=Path)
parser.add_argument('--free-tier-confirmed', action='store_true')
parser.add_argument('--pace-seconds', type=float, default=13,
                    help='Pause before each new hosted plan; excluded from measured latency')
parser.add_argument('--capacity-retries', type=int, choices=range(4), default=2,
                    help='Bounded 60-second recovery attempts for HTTP 503 only; never retry 429')
args = parser.parse_args()
if args.planned and (not args.project_root or not args.free_tier_confirmed):
    parser.error('--planned requires --project-root and --free-tier-confirmed')
rows = [json.loads(line) for line in args.gold.read_text().splitlines() if line.strip()]
validate_gold(rows)
qdrant = load_qdrant_settings(args.project_root or Path.cwd(), args.url)
index = HybridIndex(args.directory, args.revision, qdrant.url or None, api_key=qdrant.api_key or None)


async def run():
    failure_status = None
    async def record_provider_error(response):
        nonlocal failure_status
        if response.status_code not in {429, 503, 404}:
            return
        await response.aread()
        failure_status = response.status_code
        event = dict(model=response.request.url.path.rsplit('/', 1)[-1].split(':')[0],
                     status=response.status_code, retry_after=response.headers.get('retry-after'))
        try:
            details = response.json().get('error', {}).get('details', [])
        except ValueError:
            details = []
        # Preserve quota diagnostics without response messages, project IDs,
        # request bodies, URLs, credentials, or arbitrary provider metadata.
        event['limits'] = [{key: item.get(key) for key in ('quotaMetric', 'quotaId', 'quotaValue')}
                           for detail in details for item in detail.get('violations', [])]
        event['retry_delays'] = [detail['retryDelay'] for detail in details if 'retryDelay' in detail]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.with_suffix('.provider-events.jsonl').open('a') as events:
            events.write(json.dumps(event) + '\n')
    async with httpx.AsyncClient(event_hooks={'response': [record_provider_error]}) as client:
        service = None
        if args.planned:
            settings = load_retrieval_settings(args.project_root)
            service = AnswerService(GeminiRouter(client, settings.gemini_api_key,
                                                list(settings.models)), index.search)
        configuration = dict(mode=args.mode, embedding_revision=args.revision,
            corpus_sha256=hashlib.sha256((args.directory/'passages.jsonl').read_bytes()).hexdigest(),
            planner_models=list(settings.models) if service else [],
            planner_code_sha256=hashlib.sha256(
                (Path(__file__).parents[2]/'app/server/rahbar/retrieval/answer.py').read_bytes() +
                (Path(__file__).parents[2]/'app/server/rahbar/retrieval/gemini.py').read_bytes()).hexdigest()
                if service else None)
        for attempt in range(args.capacity_retries + 1):
            failure_status = None
            try:
                await evaluate_retrieval(index, rows, args.output, configuration,
                                         planner=service, split=args.split, pace_seconds=args.pace_seconds)
                break
            except QuotaExhausted:
                if failure_status != 503 or attempt == args.capacity_retries:
                    raise
                print(f'HTTP 503: checkpoint saved; capacity retry {attempt + 1} after 60 seconds', flush=True)
                await asyncio.sleep(60)


try:
    asyncio.run(run())
finally:
    index.client.close()
