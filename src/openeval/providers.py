from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Protocol

from openeval.models import Case


class ProviderError(Exception):
    """An evaluation provider could not produce a result."""


@dataclass(frozen=True)
class Judgement:
    score: float
    reasoning: str


class Judge(Protocol):
    async def assess(self, case: Case) -> Judgement: ...


class FakeJudge:
    """Offline, reproducible provider for development; not a real semantic judge."""

    def __init__(self, failure_cases: frozenset[str] = frozenset()):
        self.failure_cases = failure_cases

    async def assess(self, case: Case) -> Judgement:
        if case.id in self.failure_cases:
            raise ProviderError("fake provider could not evaluate this case")
        ratio = SequenceMatcher(
            None, case.actual_output.casefold(), case.expected_output.casefold()
        ).ratio()
        return Judgement(score=ratio, reasoning="Synthetic string-similarity score")
