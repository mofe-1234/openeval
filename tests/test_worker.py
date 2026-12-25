import tempfile
import unittest
from pathlib import Path

from openeval.evaluator import Evaluator
from openeval.models import Case, DatasetCreate, Metric, RunCreate, RunStatus
from openeval.providers import FakeJudge
from openeval.repository import Repository
from openeval.worker import Worker


class WorkerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Repository(Path(self.directory.name) / "test.sqlite3")
        self.repository.initialize()

    def make_run(self, metric: Metric) -> str:
        dataset = self.repository.create_dataset(
            DatasetCreate(
                name="smoke",
                cases=[
                    Case(id="case-1", input="Capital?", actual_output="Paris",
                         expected_output="Paris"),
                    Case(id="case-2", input="2 + 2?", actual_output="5",
                         expected_output="4"),
                ],
            )
        )
        return self.repository.create_run(RunCreate(dataset_id=dataset.id, metric=metric)).id

    async def test_empty_queue(self) -> None:
        worker = Worker(self.repository, Evaluator(FakeJudge()))
        self.assertFalse(await worker.process_next())

    async def test_exact_match_run(self) -> None:
        run_id = self.make_run(Metric.EXACT_MATCH)
        worker = Worker(self.repository, Evaluator(FakeJudge()))
        self.assertTrue(await worker.process_next())
        self.assertEqual(self.repository.get_run(run_id).status, RunStatus.COMPLETED)
        self.assertEqual([r.score for r in self.repository.get_results(run_id)], [1.0, 0.0])
        self.assertFalse(await worker.process_next())

    async def test_semantic_run_with_fake_judge(self) -> None:
        run_id = self.make_run(Metric.SEMANTIC_CORRECTNESS)
        worker = Worker(self.repository, Evaluator(FakeJudge()))
        self.assertTrue(await worker.process_next())
        self.assertEqual(self.repository.get_run(run_id).status, RunStatus.COMPLETED)
        self.assertEqual(len(self.repository.get_results(run_id)), 2)


if __name__ == "__main__":
    unittest.main()
