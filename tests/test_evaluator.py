import unittest

from openeval.evaluator import Evaluator
from openeval.models import Case, Metric
from openeval.providers import FakeJudge, ProviderError


class EvaluatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_match_does_not_call_provider(self) -> None:
        evaluator = Evaluator(FakeJudge(frozenset({"c"})))
        case = Case(id="c", input="Test", actual_output="x", expected_output="x")
        self.assertEqual((await evaluator.evaluate(case, Metric.EXACT_MATCH)).score, 1)

    async def test_provider_failure_propagates(self) -> None:
        evaluator = Evaluator(FakeJudge(frozenset({"c"})))
        case = Case(id="c", input="Test", actual_output="x", expected_output="x")
        with self.assertRaises(ProviderError):
            await evaluator.evaluate(case, Metric.SEMANTIC_CORRECTNESS)
