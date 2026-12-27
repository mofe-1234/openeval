import asyncio
import logging

from openeval.config import Settings
from openeval.evaluator import Evaluator
from openeval.models import EvaluationResult, RunStatus
from openeval.providers import FakeJudge, ProviderError
from openeval.repository import Repository

logger = logging.getLogger(__name__)


class Worker:
    def __init__(self, repository: Repository, evaluator: Evaluator):
        self.repository = repository
        self.evaluator = evaluator

    async def process_next(self) -> bool:
        run = self.repository.claim_next()
        if run is None:
            return False

        try:
            dataset = self.repository.get_dataset(run.dataset_id)
            successful_cases = 0
            failed_cases = 0
            for case in dataset.cases:
                try:
                    result = await self.evaluator.evaluate(case, run.metric)
                except ProviderError:
                    failed_cases += 1
                    result = EvaluationResult(
                        case_id=case.id,
                        error=(
                            "provider failed to evaluate this case; inspect provider "
                            "availability and retry the run"
                        ),
                    )
                    logger.warning(
                        "Provider failed to evaluate case %s in run %s", case.id, run.id
                    )
                else:
                    successful_cases += 1
                self.repository.record_result(run.id, result)
        except Exception:
            logger.exception("Unexpected failure in run %s", run.id)
            self.repository.finish_run(run.id, RunStatus.FAILED, "internal error")
        else:
            if failed_cases == 0:
                self.repository.finish_run(run.id, RunStatus.COMPLETED)
            elif successful_cases == 0:
                self.repository.finish_run(
                    run.id, RunStatus.FAILED, "all evaluation cases failed"
                )
            else:
                self.repository.finish_run(run.id, RunStatus.COMPLETED_WITH_ERRORS)
        return True


async def serve(settings: Settings) -> None:
    repository = Repository(settings.db_path)
    repository.initialize()
    worker = Worker(repository, Evaluator(FakeJudge(settings.fake_failure_cases)))
    while True:
        if not await worker.process_next():
            await asyncio.sleep(settings.poll_interval)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve(Settings.from_env()))


if __name__ == "__main__":
    main()
