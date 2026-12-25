from openeval.models import Case, EvaluationResult, Metric
from openeval.providers import Judge


class Evaluator:
    def __init__(self, judge: Judge):
        self.judge = judge

    async def evaluate(self, case: Case, metric: Metric) -> EvaluationResult:
        if metric == Metric.EXACT_MATCH:
            return EvaluationResult(
                case_id=case.id,
                score=float(case.actual_output == case.expected_output),
                reasoning="Exact string comparison",
            )
        judgement = await self.judge.assess(case)
        return EvaluationResult(
            case_id=case.id, score=judgement.score, reasoning=judgement.reasoning
        )
