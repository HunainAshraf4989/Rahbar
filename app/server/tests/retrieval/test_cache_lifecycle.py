import asyncio
import json
import threading

from rahbar.retrieval.cache_lifecycle import LessonCacheLifecycle, source_units
from test_lesson_cache import index


def manager(source, tmp_path, **kwargs):
    return LessonCacheLifecycle(source, ('u',), lesson_id='lesson', content_version='v1',
        log_path=tmp_path/'cache.jsonl', **kwargs)


async def until(predicate):
    async with asyncio.timeout(3):
        while not predicate():
            await asyncio.sleep(.005)


def test_source_mapping_requires_topic_and_hash_and_keeps_multiple_units():
    rows = [dict(topics=['Relays (Theory + Practical)'], unit_ids=['u','v'],
                 provenance=[dict(source_hash='correct')]),
            dict(topics=['Relays'], unit_ids=['wrong'], provenance=[dict(source_hash='other')]),
            dict(topics=['Fuses'], unit_ids=['unrelated'], provenance=[dict(source_hash='correct')])]
    assert source_units(rows, {'relays'}, 'correct') == ('u','v')
    assert source_units(rows, {'relay'}, 'correct') == ()  # no fuzzy topic guessing


def test_connections_share_warm_refresh_and_release(tmp_path):
    async def run():
        source = index()
        cache = manager(source, tmp_path, ttl_seconds=.15)
        cache.acquire('a')
        cache.acquire('b')
        await until(lambda: cache.cache is not None)
        assert source.client.retrieve.call_count == 1
        assert cache.search('relay')[0]['passage_id'] == '0'
        first = cache.cache
        await until(lambda: cache.cache is not first)
        assert source.client.retrieve.call_count == 2
        cache.release('a')
        assert cache.search('relay')
        cache.release('b')
        assert cache.search('relay') == []
        await cache.close()
        assert cache.task.done()
    asyncio.run(run())


def test_close_during_warm_discards_late_vectors_and_drains_worker(tmp_path):
    async def run():
        source = index()
        entered, proceed = threading.Event(), threading.Event()
        points = source.client.retrieve.return_value
        def slow(*args, **kwargs):
            entered.set()
            assert proceed.wait(3)
            return points
        source.client.retrieve.side_effect = slow
        cache = manager(source, tmp_path)
        cache.acquire('a')
        await until(entered.is_set)
        assert cache.search('relay') == []
        cache.release('a')
        closing = asyncio.create_task(cache.close())
        await asyncio.sleep(0)
        assert not closing.done()
        proceed.set()
        await closing
        assert cache.cache is None
        events = [json.loads(line)['event'] for line in (tmp_path/'cache.jsonl').read_text().splitlines()]
        assert 'cache.warm_discarded' in events
    asyncio.run(run())


def test_refresh_failure_expires_and_recovers_without_learner_retry(tmp_path):
    async def run():
        source = index()
        cache = manager(source, tmp_path, ttl_seconds=.1)
        cache.acquire('a')
        await until(lambda: cache.cache is not None)
        points = source.client.retrieve.return_value
        source.client.retrieve.side_effect = RuntimeError('secret provider detail')
        await until(lambda: source.client.retrieve.call_count >= 3)
        assert cache.search('relay') == []
        source.client.retrieve.side_effect = None
        source.client.retrieve.return_value = points
        await until(lambda: bool(cache.search('relay')))
        await cache.close()
        log = (tmp_path/'cache.jsonl').read_text()
        assert 'cache.warm_failed' in log and 'secret' not in log
    asyncio.run(run())


def test_new_connection_cannot_publish_prior_generation_or_index(tmp_path):
    async def run():
        source = index()
        cache = manager(source, tmp_path)
        entered, proceed = threading.Event(), threading.Event()
        points = source.client.retrieve.return_value
        def slow(*args, **kwargs):
            entered.set()
            assert proceed.wait(3)
            return points
        source.client.retrieve.side_effect = slow
        cache.acquire('old')
        await until(entered.is_set)
        cache.release('old')
        source.collection = 'release-2'
        cache.acquire('new')
        proceed.set()
        await until(lambda: cache.cache is not None)
        assert cache.cache.collection == 'release-2'
        assert source.client.retrieve.call_count == 2
        await cache.close()
    asyncio.run(run())


def test_unmapped_lessons_never_fetch_vectors(tmp_path):
    async def run():
        source = index()
        cache = LessonCacheLifecycle(source, (), lesson_id='l', content_version='v', log_path=tmp_path/'log')
        cache.acquire('a')
        assert cache.search('relay') == []
        source.client.retrieve.assert_not_called()
        await cache.close()
    asyncio.run(run())
