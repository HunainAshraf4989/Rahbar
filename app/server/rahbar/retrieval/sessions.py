"""Shared optimistic-concurrency error for volatile retrieval test sessions."""


class SessionConflict(ValueError):
    pass
