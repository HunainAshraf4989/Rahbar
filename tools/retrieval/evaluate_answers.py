"""Run reviewed gold through the text answer service; checkpoint for RAGAS/human grading."""
import argparse
import asyncio
import json
from pathlib import Path

import httpx
from rahbar.config import load_qdrant_settings, load_retrieval_settings
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.answer_evaluation import evaluate_answers
from rahbar.retrieval.evaluation import validate_gold
from rahbar.retrieval.gemini import GeminiRouter
from rahbar.retrieval.hybrid import HybridIndex


async def main(args):
    rows = [json.loads(line) for line in args.gold.read_text().splitlines() if line.strip()]
    validate_gold(rows)  # Reject draft inputs before loading models or calling providers.
    settings = load_retrieval_settings(args.project_root)
    qdrant = load_qdrant_settings(args.project_root or Path.cwd(), args.url)
    index = HybridIndex(args.directory, args.revision, qdrant.url or None, api_key=qdrant.api_key or None)
    try:
        async with httpx.AsyncClient() as client:
            service = AnswerService(GeminiRouter(client, settings.gemini_api_key, list(settings.models)),
                                    lambda q, k: index.search(q, k, reviewed_only=args.content_policy == 'reviewed',
                            prepared_only=args.content_policy == 'prepared-facts'),
                        allow_prepared=args.content_policy == 'prepared-facts')
            await evaluate_answers(service, rows, index.by_id, args.output,
                                   {'collection': index.collection, 'models': settings.models,
                                    'embedding_revision': args.revision, 'content_policy': args.content_policy}, args.split)
    finally:
        index.client.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('gold', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--url')
    parser.add_argument('--content-policy', choices=['prepared-facts', 'reviewed'], default='prepared-facts')
    parser.add_argument('--split', choices=['development', 'test'], default='development')
    parser.add_argument('--project-root', type=Path, required=True)
    parser.add_argument('--free-tier-confirmed', action='store_true', required=True)
    asyncio.run(main(parser.parse_args()))
