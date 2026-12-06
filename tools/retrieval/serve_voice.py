"""Run course retrieval through the existing local lecture/voice endpoints."""
import argparse
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from rahbar.api import create_app
from rahbar.config import load_qdrant_settings, load_retrieval_settings, load_settings
from rahbar.contracts.models import PreparedLesson, TeachingContext
from rahbar.engine.course_pipeline import CoursePipeline
from rahbar.providers.elevenlabs import ElevenLabs
from rahbar.retrieval.answer import AnswerService
from rahbar.retrieval.gemini import GeminiRouter
from rahbar.retrieval.hybrid import HybridIndex
from rahbar.retrieval.lesson_cache import LessonEvidenceCache


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--project-root', type=Path, required=True)
    parser.add_argument('--lecture-directory', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--lesson-unit', help='Explicit corpus unit mapped to this prepared lesson')
    parser.add_argument('--free-tier-confirmed', action='store_true', required=True)
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    speech_settings = load_settings(args.project_root / '.env')
    settings = load_retrieval_settings(args.project_root)
    qdrant = load_qdrant_settings(args.project_root)
    lesson = PreparedLesson.model_validate_json((args.lecture_directory / 'lesson.json').read_text())
    index = HybridIndex(args.directory, args.revision, qdrant.url or None, api_key=qdrant.api_key or None)
    try:
        cache = LessonEvidenceCache(index, args.lesson_unit) if args.lesson_unit else None
        if cache is not None and not cache.warm():
            raise ValueError('The selected corpus unit has no cacheable lesson evidence')
        client = httpx.AsyncClient(follow_redirects=False)
        service = AnswerService(GeminiRouter(client, settings.gemini_api_key, list(settings.models)),
            lambda q, k: index.search(q, k), cached_search=cache.search if cache else None,
            index_version=index.collection, log_path=args.project_root / '.cache/logs/retrieval.jsonl')
        speech = ElevenLabs(speech_settings, client)
        pipeline = CoursePipeline(speech, service, speech, lesson_id=lesson.lesson_id,
            content_version=lesson.content_version, log_path=args.project_root / '.cache/logs/pipeline.jsonl')
        teaching = TeachingContext(course_id='relay-demo', content_version=lesson.content_version,
            unit_id=lesson.unit_id, lesson_id=lesson.lesson_id, mode='tutor')
        app = create_app(pipeline, project_root=args.project_root,
            lecture_directory=args.lecture_directory, teaching_context=teaching)
        existing_lifespan = app.router.lifespan_context

        @asynccontextmanager
        async def lifespan(app):
            async with client:
                async with existing_lifespan(app):
                    yield

        app.router.lifespan_context = lifespan
        uvicorn.run(app, host='127.0.0.1', port=args.port)
    finally:
        index.client.close()


if __name__ == '__main__':
    main()
