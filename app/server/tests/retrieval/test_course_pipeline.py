"""Python orchestration round trips without website routes or playback state."""
import asyncio
import io
import json
import wave
from unittest.mock import Mock

import httpx
import pytest
from rahbar.bootstrap import build_course_pipeline
from rahbar.config import Settings
from rahbar.contracts.models import TeachingContext
from rahbar.contracts.ports import TurnContext
from rahbar.engine.audio import pcm_to_wav
from rahbar.engine.runtime import ProviderError
from rahbar.retrieval.gemini import GeminiRouter
from test_cache_lifecycle import until
from test_lesson_cache import index


@pytest.mark.parametrize('recovery', [False, True])
def test_voice_round_trip_and_automatic_cache_lifecycle(tmp_path, recovery):
    async def run():
        source = index()
        source.records[0]['topics'] = ['Relays']
        source.search = Mock(return_value=[source.records[2]])
        payloads, speech_calls = [], []
        def handle(request):
            if request.url.host == 'generativelanguage.googleapis.com':
                payloads.append(json.loads(json.loads(request.content)['contents'][0]['parts'][0]['text']))
                record = source.records[2 if recovery else 0]
                decision = (dict(outcome='retrieve', queries=['wiper purpose'])
                    if recovery and len(payloads) == 1 else dict(outcome='answered', sentences=[
                        dict(text=record['canonical_text'], citations=[dict(
                            passage_id=record['passage_id'], quote=record['canonical_text'])])]))
                decision['response_language'] = 'en'
                return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP',
                    'content': {'parts': [{'text': json.dumps(decision)}]}}]})
            speech_calls.append(request.url.path)
            if request.url.path.endswith('speech-to-text'):
                return httpx.Response(200, json={'text': 'the relay'})
            return httpx.Response(200, content=b'\x01\x00' * 2400,
                                  headers={'content-type': 'audio/pcm'})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            teaching = TeachingContext(course_id='c', content_version='v', unit_id='u',
                                       lesson_id='l', mode='tutor')
            pipeline = build_course_pipeline(Settings('fixture', 'voice'), client,
                router=GeminiRouter(client, 'fixture', ['fixture-model']), index=source,
                teaching=teaching, source_topics={'Relays'}, source_hash='hash', log_directory=tmp_path)
            pipeline.enter_lesson(teaching, 'session')
            await until(lambda: pipeline.cache.cache is not None)
            assert pipeline.cache.unit_ids == ('u',)
            context = TurnContext('s', 't', 0, 'e', asyncio.Event(),
                history=(('What does it do?', 'Which component?'),), pending_question='What does it do?')
            result = await pipeline.run(pcm_to_wav(b'\x01\x00' * 1600, 16000), teaching, context)
            with wave.open(io.BytesIO(result.wav), "rb") as wav:
                assert (wav.getframerate(), wav.getnchannels(), wav.getnframes()) == (24000, 1, 2400)
            assert result.outcome == 'answered' and result.transcript == 'the relay'
            assert len(speech_calls) == 2 and len(payloads) == (2 if recovery else 1)
            assert all(p['pending_question'] == 'What does it do?' for p in payloads)
            assert all(p['history'] == [{'question': 'What does it do?', 'answer': 'Which component?'}]
                       for p in payloads)
            if recovery:
                source.search.assert_called_once_with('wiper purpose', 10)
            else:
                source.search.assert_not_called()
            assert pipeline.cache.owners == {'session'}
            pipeline.leave_lesson('session')
            assert pipeline.cache.search('relay') == []
            await pipeline.close()
            assert pipeline.cache.task.done()
        rows = [json.loads(line) for line in (tmp_path/'pipeline.jsonl').read_text().splitlines()]
        assert rows[-1]['event'] == 'request.completed'
        assert {'stt', 'course_answering', 'tts'} <= {r.get('stage') for r in rows}
    asyncio.run(run())


def test_failed_and_cancelled_turns_release_cache_without_speech(tmp_path):
    async def run():
        source = index()
        source.search = Mock(return_value=[])
        calls = []
        def handle(request):
            calls.append(request.url.host)
            return httpx.Response(503)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            teaching = TeachingContext(course_id='c', content_version='v', unit_id='u',
                                       lesson_id='l', mode='tutor')
            pipeline = build_course_pipeline(Settings('fixture', 'voice'), client,
                router=GeminiRouter(client, 'fixture', ['fixture-model']), index=source,
                teaching=teaching, source_topics={'unmapped'}, source_hash='hash', log_directory=tmp_path)
            context = TurnContext('s', 't', 0, 'e', asyncio.Event())
            with pytest.raises(ProviderError):
                await pipeline.run_text('question', teaching, context)
            assert not pipeline.cache.owners
            context.cancelled.set()
            with pytest.raises(asyncio.CancelledError):
                await pipeline.run_text('question', teaching, context)
            assert calls == ['generativelanguage.googleapis.com']
            assert not pipeline.cache.owners
            await pipeline.close()
    asyncio.run(run())
