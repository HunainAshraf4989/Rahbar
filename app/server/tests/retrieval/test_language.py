"""Language choice stays in the answering call; speech follows the verified reply."""

import asyncio
import json

import httpx
import pytest
from pydantic import ValidationError
from rahbar.bootstrap import build_course_pipeline
from rahbar.config import Settings
from rahbar.contracts.models import TeachingContext
from rahbar.contracts.ports import TurnContext
from rahbar.engine.audio import pcm_to_wav
from rahbar.language import ANSWER_LANGUAGE_POLICY
from rahbar.retrieval.answer import REFUSAL, AnswerService
from rahbar.retrieval.gemini import GeminiRouter
from rahbar.retrieval.orchestration import Decision
from test_lesson_cache import index
from test_orchestration import Router, passage

ENGLISH = 'A relay is a switch.'
URDU = 'relay ایک برقی سوئچ ہے۔'


def answer(language, text):
    return dict(response_language=language, outcome='answered', sentences=[
        dict(text=text, citations=[dict(passage_id='p', quote=ENGLISH)])])


@pytest.mark.parametrize('question,language,text', [
    ('How does the main relay work?', 'en', ENGLISH),
    ('Yeh relay kaise kaam karti hai?', 'ur', URDU),
    ('relay کا purpose کیا ہے؟', 'ur', URDU),
    ('ریلے کا کام کیا ہے؟', 'ur', URDU),
])
def test_language_is_selected_in_the_existing_answering_call(question, language, text):
    router = Router([answer(language, text)])
    result = asyncio.run(AnswerService(router, lambda q,k:[passage()]).answer(question, []))
    assert result.text == text
    assert len(router.calls) == 1
    instruction, payload, schema = router.calls[0]
    assert ANSWER_LANGUAGE_POLICY in instruction
    assert 'Answer language: English.' not in instruction
    assert payload['question'] == question
    assert 'response_language' in schema['required']
    assert schema['properties']['response_language']['enum'] == ['en', 'ur']


def test_recovery_preserves_the_original_mixed_question_without_a_language_call():
    router = Router([dict(outcome='retrieve', queries=['relay function'], response_language='ur'),
                     answer('ur', URDU)])
    question = 'Yeh relay kaise kaam karti hai?'
    result = asyncio.run(AnswerService(router, lambda q,k:[passage()],
        cached_search=lambda q,k:[passage()]).answer(question, []))
    assert result.text == URDU and len(router.calls) == 2
    assert all(call[1]['question'] == question for call in router.calls)
    assert all(ANSWER_LANGUAGE_POLICY in call[0] for call in router.calls)


def test_english_clarification_selection_keeps_the_pending_mixed_question():
    original = 'Yeh kis tarah kaam karta hai?'
    history = [dict(question=original, answer='کیا آپ relay یا fuse کی بات کر رہے ہیں؟')]
    router = Router([answer('ur', URDU)])
    result = asyncio.run(AnswerService(router,lambda q,k:[passage()]).answer(
        'The relay', history, pending_question=original))
    assert result.text == URDU
    assert router.calls[0][1]['pending_question'] == original
    assert router.calls[0][1]['history'] == history
    assert router.calls[0][1]['question'] == 'The relay'


def test_new_english_question_can_switch_from_an_urdu_conversation():
    router = Router([answer('en', ENGLISH)])
    result = asyncio.run(AnswerService(router,lambda q,k:[passage()]).answer(
        'What is a relay?', [dict(question='شکریہ', answer='خوش رہیں۔')]))
    assert result.text == ENGLISH and len(router.calls) == 1


@pytest.mark.parametrize('language,question', [('en','Unsupported question?'), ('ur','Is ka jawab?')])
def test_fixed_refusal_uses_the_language_selected_by_the_same_call(language,question):
    router = Router([dict(outcome='refused',response_language=language)])
    result = asyncio.run(AnswerService(router,lambda q,k:[]).answer(question,[]))
    assert result.text == (REFUSAL if language=='ur' else
        'The available course material does not support an answer to this question. Please ask your instructor.')
    assert len(router.calls) == 1


@pytest.mark.parametrize('outcome,text', [
    ('clarification','کیا آپ relay کی بات کر رہے ہیں؟'), ('social','خوش رہیں۔')])
def test_urdu_social_and_clarification_replies(outcome,text):
    router = Router([dict(outcome=outcome,message=text,response_language='ur')])
    result = asyncio.run(AnswerService(router,lambda q,k:[]).answer('Samjha dein?',[]))
    assert result.outcome == outcome and result.text == text
    assert len(router.calls) == 1


@pytest.mark.parametrize('language,text', [('en',URDU),('ur',ENGLISH)])
def test_reply_script_must_match_the_declared_language(language,text):
    with pytest.raises(ValidationError,match='response_language'):
        Decision.model_validate(answer(language,text))


@pytest.mark.parametrize('question,language,text', [
    ('What is a relay?', 'en', ENGLISH),
    ('Yeh relay kya hai?', 'ur', URDU),
    ('relay کا کام کیا ہے؟', 'ur', URDU),
])
def test_spoken_question_retains_transcript_and_selects_matching_tts_locale(tmp_path,question,language,text):
    async def run():
        source=index()
        record=source.records[0]
        source.search=lambda q,k:[record]
        calls=[]
        def handle(request):
            calls.append(request.url.path)
            if request.url.path.endswith('speech-to-text'):
                return httpx.Response(200,json={'text':question})
            if request.url.host=='generativelanguage.googleapis.com':
                body=json.loads(request.content)
                payload=json.loads(body['contents'][0]['parts'][0]['text'])
                assert payload['question']==question
                decision=dict(response_language=language,outcome='answered',sentences=[dict(
                    text=text,citations=[dict(passage_id=record['passage_id'],quote=record['canonical_text'])])])
                return httpx.Response(200,json={'candidates':[{'finishReason':'STOP',
                    'content':{'parts':[{'text':json.dumps(decision)}]}}]})
            assert json.loads(request.content)['language_code']==language
            assert json.loads(request.content)['text']==text
            return httpx.Response(200,content=b'\x01\x00'*2400,headers={'content-type':'audio/pcm'})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            pipeline=build_course_pipeline(Settings('fixture','voice'),client,
                router=GeminiRouter(client,'fixture',['fixture-model']),index=source,
                teaching=TeachingContext(course_id='c',content_version='v',unit_id='u',lesson_id='l',mode='tutor'),
                source_topics={'unmapped'},source_hash='hash',log_directory=tmp_path)
            try:
                result=await pipeline.run(pcm_to_wav(b'\x01\x00'*1600,16000),
                    TeachingContext(course_id='c',content_version='v',unit_id='u',lesson_id='l',mode='tutor'),
                    TurnContext('s','t',0,'e',asyncio.Event()))
                assert result.transcript==question and result.outcome=='answered'
                assert result.sentences[0].canonical_text==text
                assert result.providers[-1].language==language
                assert len(calls)==3  # STT, one answering call, TTS.
            finally:
                await pipeline.close()
    asyncio.run(run())
