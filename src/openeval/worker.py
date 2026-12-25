import asyncio
import logging

from openeval.config import Settings
from openeval.evaluator import Evaluator
from openeval.models import RunStatus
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
            for case in dataset.cases:
                result = await self.evaluator.evaluate(case, run.metric)
                self.repository.record_result(run.id, result)
        except ProviderError as exc:
            logger.warning("Evaluation run %s failed: %s", run.id, exc)
            self.repository.finish_run(run.id, RunStatus.FAILED, str(exc))
        except Exception:
            logger.exception("Unexpected failure in run %s", run.id)
            self.repository.finish_run(run.id, RunStatus.FAILED, "internal error")
        else:
            self.repository.finish_run(run.id, RunStatus.COMPLETED)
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
