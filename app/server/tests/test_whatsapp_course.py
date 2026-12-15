"""Offline signed webhook -> course orchestration -> outbound Meta payload."""

import asyncio
import base64
import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import FastAPI
from rahbar.bootstrap import build_course_answers
from rahbar.whatsapp.config import WhatsAppSettings
from rahbar.whatsapp.meta import AmbiguousSend, ChannelError, MetaClient
from rahbar.whatsapp.tutor import WhatsAppTutor
from rahbar.whatsapp.webhook import create_webhook_router
from rahbar.whatsapp.worker import EXPIRED_REFERENCE, UNAVAILABLE, WhatsAppWorker


def job(kind):
    return SimpleNamespace(job=dict(
        message_kind=kind, input_content="123" if kind == "audio" else "What is a fuse?",
        sender="923001234567", provider_message_id="wamid.question",
        source_timestamp=int(time.time()), text_state="pending", audio_state="pending", attempts=1,
    ))


def store_for(lease):
    store = Mock()
    store.claim.return_value = lease
    store.authorized.return_value = True
    store.history.return_value = []
    store.update.side_effect = lambda item, **fields: item.job.update(fields)
    return store


@pytest.mark.parametrize("kind", ["text", "audio"])
def test_signed_course_turn(tmp_path, kind):
    async def scenario():
        lease = job(kind)
        store = store_for(lease)
        settings = WhatsAppSettings("12345678", "87654321", "token", "secret", "verify")
        item = dict(id="wamid.question", timestamp=str(int(time.time())), type=kind)
        item["from"] = lease.job["sender"]
        item[kind] = {"body": "What is a fuse?"} if kind == "text" else {"id": "123"}
        value = dict(messaging_product="whatsapp", messages=[item],
                     metadata=dict(phone_number_id=settings.phone_number_id))
        entry = dict(id=settings.business_account_id, changes=[dict(field="messages", value=value)])
        body = json.dumps(dict(object="whatsapp_business_account", entry=[entry])).encode()
        signature = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
        accepted = []

        async def accept(messages):
            accepted.extend(messages)

        app = FastAPI()
        app.include_router(create_webhook_router(settings, accept))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="https://local.test") as client:
            response = await client.post("/webhooks/whatsapp", content=body,
                                         headers={"x-hub-signature-256": "sha256=" + signature})
            assert response.status_code == 200
        message, = accepted
        lease.job.update(message_kind=message.kind, input_content=message.content)
        answer = "A fuse protects a circuit."
        hit = dict(passage_id="fuse-source", canonical_text=answer,
                   provenance=[dict(location="page", source_hash="hash")])
        index = SimpleNamespace(collection="course", search=Mock(return_value=[hit]))
        sentence = dict(text=answer, citations=[dict(passage_id="fuse-source", quote=answer)])
        decision = dict(outcome="answered", response_language="en", sentences=[sentence])
        router = AsyncMock()
        router.generate_once.return_value = SimpleNamespace(model="offline", data=decision)
        answers = build_course_answers(router, index, tmp_path)
        speech_calls = []

        class Speech:
            async def transcribe_file(self, wav, context):
                speech_calls.append("stt")
                return SimpleNamespace(final=True, turn_id=context.turn_id, text="What is a fuse?")

            async def synthesize(self, text, context):
                speech_calls.append(text.text)
                audio = SimpleNamespace(sentence_id=text.sentence_id, chunk_sequence=0,
                                        data=base64.b64encode(bytes(4800)).decode())
                yield SimpleNamespace(sample_rate=24000, audio=audio, metadata=None)

        sent = []

        def send(request):
            sent.append(json.loads(request.content))
            return httpx.Response(200, json={"messages": [{"id": "wamid.sent"}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(send)) as client:
            meta = MetaClient(settings, client)
            meta.download = AsyncMock(return_value=(b"ogg", "audio/ogg"))
            meta.upload = AsyncMock(return_value="456")
            codec = AsyncMock()
            worker = WhatsAppWorker(store, meta, WhatsAppTutor(answers, Speech()), codec)
            await worker.process(lease)
            index.search.assert_called_once_with("What is a fuse?", 10)
            assert lease.job["answer_text"] == answer
            payload, = sent
            assert payload["type"] == kind
            if kind == "text":
                assert payload["text"]["body"] == answer
                assert speech_calls == []
                meta.upload.assert_not_awaited()
                meta.download.assert_not_awaited()
            else:
                assert payload["audio"] == {"id": "456", "voice": True}
                assert speech_calls == ["stt", answer]
                assert codec.outgoing.await_args.args[0].startswith(b"RIFF")

    asyncio.run(scenario())


@pytest.mark.parametrize("kind", ["audio", "text"])
@pytest.mark.parametrize("case", ["expired", "failed", "ambiguous", "retry", "revoked", "sent"])
def test_delivery_cases(kind, case):
    lease = job(kind)
    store = store_for(lease)
    tutor, meta, codec = AsyncMock(), AsyncMock(), AsyncMock()
    tutor.answer.return_value = "Course answer"
    tutor.transcribe.return_value = "Question"
    meta.download.return_value = (b"ogg", "audio/ogg")
    meta.upload.return_value = "456"
    meta.send.return_value = "wamid.reply"
    if case == "expired":
        lease.job["quoted_message_id"] = "missing"
    elif case == "failed":
        lease.job["attempts"] = 3
        tutor.answer.side_effect = ChannelError("unavailable")
    elif case == "ambiguous":
        meta.send.side_effect = AmbiguousSend("timeout")
    elif case == "retry":
        lease.job.update(answer_text="Course answer", reply_media_id="456")
    elif case == "revoked":
        store.authorized.return_value = False
    elif case == "sent":
        lease.job.update(answer_text="Course answer")
        lease.job[kind + "_state"] = "sent"
    worker = WhatsAppWorker(store, meta, tutor, codec)
    assert asyncio.run(worker.run_once())
    store.release.assert_called_once_with(lease)
    if case in {"revoked", "sent"}:
        meta.send.assert_not_awaited()
        tutor.answer.assert_not_awaited()
        return
    if case == "ambiguous":
        store.finish.assert_called_once_with(lease, "unknown")
        store.retry.assert_not_called()
    if case in {"expired", "retry"}:
        tutor.answer.assert_not_awaited()
    text = {"expired": EXPIRED_REFERENCE, "failed": UNAVAILABLE}.get(case, "Course answer")
    assert meta.send.await_count == 1
    if kind == "text":
        assert meta.send.await_args.kwargs == {"text": text}
        tutor.speak.assert_not_awaited()
    else:
        assert meta.send.await_args.kwargs == {"media_id": "456"}
        if case == "retry":
            tutor.speak.assert_not_awaited()
        else:
            tutor.speak.assert_awaited_once_with(text)
