"""Account-bound practice, independent of formal pass and completion records."""
import asyncio
import hashlib
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg2.extras import Json
from pydantic import BaseModel, ConfigDict

from rahbar import battery_questions, fuse_questions, relay_questions

BANKS = {
    ("relay-demo", "battery-construction-v1", "battery", "battery-construction"): battery_questions,
    ("relay-demo", "relay-demo-v1", "relay", "relay-demo"): relay_questions,
    ("relay-demo", "fuse-introduction-v1", "fuse", "fuse-introduction"): fuse_questions,
}

VERSION = "practice-v1"
UNIT = """
 SELECT a.assessment_version_id, a.unit_version_id, l.lesson_version_id::text, a.kind,
        r.course_key, r.content_version, u.unit_key, l.lesson_key
 FROM rahbar.assessment_versions a JOIN rahbar.unit_versions u USING(unit_version_id)
 JOIN rahbar.course_releases r USING(release_id)
 JOIN rahbar.lesson_versions l USING(unit_version_id)
 JOIN rahbar.lesson_publications p USING(lesson_version_id)
 WHERE l.lesson_version_id=%s AND p.published AND a.kind='quiz'
 AND a.assessment_version=%s AND a.assessment_key=u.unit_key || '-' || a.kind
 ORDER BY p.display_order,l.lesson_version_id
"""


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: str
    answers: list[int]


def grade_quiz(answers, questions=relay_questions.QUIZ):
    if len(answers) != len(questions) or any(type(a) is not int or not 0 <= a < len(q["options"])
                                        for a, q in zip(answers, questions)):
        raise HTTPException(422, "invalid_choices")
    review = [dict(choice=a, correct=q["key"], why=q["why"]) for a, q in zip(answers, questions)]
    return dict(points=sum(r["choice"] == r["correct"] for r in review), total=len(questions), review=review)


def register_practice(router: APIRouter, database, me, require_origin, limit):
    def lookup(db, principal, kind, key, digest):
        db.execute("SELECT a.request_digest,s.points,s.total,s.review FROM rahbar.assessment_attempts a "
                   "JOIN rahbar.practice_scores s USING(attempt_id) "
                   "WHERE a.principal_id=%s AND a.kind=%s AND a.idempotency_key=%s",
                   (principal, kind, key))
        row = db.fetchone()
        if row is None:
            return None
        if bytes(row[0]) != digest:
            raise HTTPException(409, "attempt_already_used")
        return dict(points=row[1], total=row[2], review=row[3])

    @router.get("/practice/{lesson_id}")
    def practice(lesson_id: UUID, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        principal = me(request).account_id
        with database() as db:
            db.execute(UNIT, (str(lesson_id), VERSION))
            units = db.fetchall()
            bank = BANKS.get(tuple(units[0][4:])) if units else None
            if not bank:
                raise HTTPException(404, "practice_unavailable")
            db.execute("SELECT DISTINCT ON (a.kind) a.kind,s.points,s.total,s.review "
                       "FROM rahbar.assessment_attempts a JOIN rahbar.practice_scores s USING(attempt_id) "
                       "WHERE a.principal_id=%s AND a.assessment_version_id IN %s "
                       "ORDER BY a.kind,s.recorded_at DESC", (principal, tuple(row[0] for row in units)))
            latest = {k: dict(points=p, total=t, review=r) for k, p, t, r in db.fetchall()}
        return dict(version=VERSION, lesson=units[0][2], latest=latest,
                    quiz=[dict(prompt=q["prompt"], options=q["options"]) for q in bank.QUIZ])

    @router.post("/practice/{lesson_id}/quiz/{attempt}")
    async def submit(lesson_id: UUID, attempt: UUID, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        require_origin(request)
        principal = (await asyncio.to_thread(me, request)).account_id
        kind = "quiz"
        limit(request, "practice-quiz", principal)
        body = bytearray()
        try:
            async with asyncio.timeout(30):
                async for chunk in request.stream():
                    body.extend(chunk)
                    if len(body) > 4096:
                        raise HTTPException(413, "too_large")
        except TimeoutError:
            raise HTTPException(408, "timeout") from None
        try:
            payload = Submission.model_validate_json(body)
        except ValueError:
            raise HTTPException(422, "invalid_submission") from None
        if payload.version != VERSION:
            raise HTTPException(409, "version_changed")
        digest = hashlib.sha256(body).digest()
        key = "practice:" + hashlib.sha256(lesson_id.bytes + attempt.bytes).hexdigest()[:32]

        def prepare():
            with database() as db:
                db.execute(UNIT, (str(lesson_id), VERSION))
                unit = next((r for r in db.fetchall() if r[3] == kind), None)
                if not unit or tuple(unit[4:]) not in BANKS:
                    raise HTTPException(404, "practice_unavailable")
                return unit, lookup(db, principal, kind, key, digest)

        (assessment, unit, _, _, *identity), existing = await asyncio.to_thread(prepare)
        bank = BANKS[tuple(identity)]
        if existing:
            return existing
        result = grade_quiz(payload.answers, bank.QUIZ)

        def save():
            choices = Json(dict(enumerate(payload.answers)))
            with database() as db:
                db.execute("INSERT INTO rahbar.assessment_attempts(principal_id,unit_version_id,"
                           "assessment_version_id,kind,idempotency_key,request_digest,quiz_choices) "
                           "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING attempt_id",
                           (principal, unit, assessment, kind, key, digest, choices))
                row = db.fetchone()
                if not row:
                    return lookup(db, principal, kind, key, digest)
                db.execute("INSERT INTO rahbar.practice_scores(attempt_id,points,total,review) "
                           "VALUES (%s,%s,%s,%s)", (row[0], result["points"], result["total"],
                                                   Json(result["review"])))
                return result
        return await asyncio.to_thread(save)
