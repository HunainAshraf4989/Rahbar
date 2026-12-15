import asyncio
import base64
from types import SimpleNamespace as NS

import pytest
from fastapi import HTTPException
from rahbar import battery_questions, fuse_questions
from rahbar.engine.audio import pcm_to_wav
from rahbar.practice import BANKS, grade_quiz, grade_viva
from rahbar.relay_questions import VIVA


@pytest.mark.parametrize("choices,score", [([1, 2, 0, 3, 1], 5), ([0, 2, 0, 3, 1], 4), ([2, 3, 2, 1, 0], 0)])
def test_mcqs(choices, score):
    result = grade_quiz(choices)
    assert result["points"] == score
    assert result["total"] == len(result["review"]) == 5
    assert "outcome" not in result


@pytest.mark.parametrize("answers", [[], [1] * 4, [-1] * 5, [4] * 5, [True] * 5, ["1"] * 5])
def test_invalid_choices(answers):
    with pytest.raises(HTTPException) as exc:
        grade_quiz(answers)
    assert exc.value.status_code == 422


def evaluate(decisions, transcript="The coil becomes an electromagnet.", questions=VIVA):
    async def transcribe(wav, context):
        return NS(final=True, turn_id=context.turn_id, text=transcript)

    async def generate(instruction, payload, schema):
        assert len(payload["questions"]) == 3
        assert all(row["lesson"] for row in payload["questions"])
        return NS(data={"responses": decisions})

    sentences = [NS(sentence_id=k, canonical_text=k) for q in questions for k in q["segments"]]
    gateway = NS(lesson=NS(sentences=sentences),
                 pipeline=NS(stt=NS(transcribe_file=transcribe), answers=NS(router=NS(generate=generate))))
    wav = base64.b64encode(pcm_to_wav(bytes(6400), 16000)).decode()
    return asyncio.run(grade_viva(gateway, [wav] * 3, questions))


def test_viva_partial_credit():
    result = evaluate([dict(usable=True, first=True, second=False)] * 3)
    assert result["points"] == 3 and result["total"] == 6
    assert "transcript" not in str(result) and "outcome" not in result


@pytest.mark.parametrize("rows,text,status", [
    ([], "", 422), ([], "a response", 503),
    ([dict(usable=False, first=False, second=False)] * 3, "noise", 422),
    ([dict(usable=True, first="yes", second=True)] * 3, "a response", 503),
])
def test_invalid_viva_has_no_score(rows, text, status):
    with pytest.raises(HTTPException) as exc:
        evaluate(rows, text)
    assert exc.value.status_code == status


def test_fuse_questions_are_independent():
    choices = [2, 0, 3, 1, 0]
    assert grade_quiz(choices, fuse_questions.QUIZ)["points"] == 5
    assert grade_quiz(choices)["points"] == 0
    result = evaluate([dict(usable=True, first=True, second=True)] * 3,
                      "Excess current heats the wire.", fuse_questions.VIVA)
    assert result["points"] == 6
    assert result["review"][0]["points"] == fuse_questions.VIVA[0]["points"]


def test_battery_practice():
    bank = BANKS[("relay-demo", "battery-construction-v1", "battery", "battery-construction")]
    assert bank is battery_questions
    assert grade_quiz([1, 0, 0, 3, 1], bank.QUIZ)["points"] == 5
    assert grade_quiz([0, 2, 1, 0, 0], bank.QUIZ)["points"] == 0
    assert all(len(q["options"]) == 4 for q in bank.QUIZ)
    result = evaluate([dict(usable=True, first=True, second=False)] * 3,
                      "Plastic partitions separate the cells.", bank.VIVA)
    assert result["points"] == 3 and result["total"] == 6
    assert result["review"][0]["points"] == bank.VIVA[0]["points"]
