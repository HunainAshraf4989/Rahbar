"""Volatile lesson conversation, promoted only after confirmed reply playback."""

from dataclasses import dataclass, field, replace

from rahbar.contracts.ports import TurnContext


@dataclass
class ConfirmedReply:
    question: str
    answer: str
    outcome: str
    pending_question: str | None


@dataclass
class LessonConversation:
    history: list[tuple[str, str]] = field(default_factory=list)
    pending_question: str | None = None

    def confirm(self, reply: ConfirmedReply) -> None:
        self.history.append((reply.question, reply.answer))
        self.history = self.history[-4:]
        while self.history and sum(len(q.encode()) + len(a.encode()) for q, a in self.history) > 8000:
            self.history.pop(0)
        self.pending_question = (reply.pending_question or reply.question
                                 if reply.outcome == "clarification" else None)

    def turn(self, context: TurnContext) -> TurnContext:
        return replace(context, history=tuple(self.history), pending_question=self.pending_question)
