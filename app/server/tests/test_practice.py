from uuid import uuid4

import pytest
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.testclient import TestClient

from rahbar import battery_questions, fuse_questions
from rahbar.practice import BANKS, grade_quiz, register_practice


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


def test_fuse_questions_are_independent():
    choices = [2, 0, 3, 1, 0]
    assert grade_quiz(choices, fuse_questions.QUIZ)["points"] == 5
    assert grade_quiz(choices)["points"] == 0


def test_battery_practice():
    bank = BANKS[("relay-demo", "battery-construction-v1", "battery", "battery-construction")]
    assert bank is battery_questions
    assert grade_quiz([1, 0, 0, 3, 1], bank.QUIZ)["points"] == 5
    assert grade_quiz([0, 2, 1, 0, 0], bank.QUIZ)["points"] == 0
    assert all(len(q["options"]) == 4 for q in bank.QUIZ)


def test_viva_has_no_submission_route():
    app = FastAPI()
    router = APIRouter()
    register_practice(router, None, None, None, None)
    app.include_router(router)
    with TestClient(app) as client:
        assert client.post(f"/practice/{uuid4()}/viva/{uuid4()}", json={}).status_code == 404
