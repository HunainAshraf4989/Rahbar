"""Volatile text lesson sessions; no database or durable learner history."""
import copy
import threading
from time import monotonic
from uuid import uuid4

from rahbar.retrieval.sessions import SessionConflict


class MemoryTextSessions:
    def __init__(self, ttl: int = 1800):
        if ttl <= 0:
            raise ValueError('Session TTL must be positive')
        self.ttl = ttl
        self.lock = threading.Lock()
        self.rows: dict[str, tuple[str, int, float, list[dict[str, str]]]] = {}

    def create(self, version: str) -> str:
        with self.lock:
            now = monotonic()
            self.rows = {key: row for key, row in self.rows.items() if row[2] > now}
            if len(self.rows) >= 1000:
                raise SessionConflict('Session capacity reached')
            identifier = uuid4().hex
            self.rows[identifier] = (version, 0, now + self.ttl, [])
            return identifier

    def load(self, identifier: str, version: str) -> tuple[int, list[dict[str, str]]]:
        with self.lock:
            row = self.rows.get(identifier)
            if row is None or row[0] != version or row[2] <= monotonic():
                raise SessionConflict('Unknown, expired, or incompatible session')
            return row[1], copy.deepcopy(row[3])

    def append(self, identifier: str, version: str, revision: int,
               history: list[dict[str, str]], question: str, approved_answer: str) -> None:
        with self.lock:
            row = self.rows.get(identifier)
            if row is None or row[0] != version or row[1] != revision or row[2] <= monotonic():
                raise SessionConflict('Turn is stale or session expired')
            # Use server state, never a caller-supplied history replacement.
            updated = [*row[3], dict(question=question, answer=approved_answer)][-4:]
            self.rows[identifier] = (version, revision + 1, monotonic() + self.ttl, updated)

    def close(self, identifier: str) -> None:
        with self.lock:
            self.rows.pop(identifier, None)
