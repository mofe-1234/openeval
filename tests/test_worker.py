import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    def make_run(
        self, metric: Metric, case_ids: tuple[str, ...] = ("case-1", "case-2")
    ) -> str:
        dataset = self.repository.create_dataset(
            DatasetCreate(
                name="smoke",
                cases=[
                    Case(
                        id=case_id,
                        input="Capital?",
                        actual_output="5" if case_id == "case-2" else "Paris",
                        expected_output="4" if case_id == "case-2" else "Paris",
                    )
                    for case_id in case_ids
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

    async def test_provider_failure_preserves_later_results(self) -> None:
        run_id = self.make_run(
            Metric.SEMANTIC_CORRECTNESS, ("case-1", "case-2", "case-3")
        )
        worker = Worker(self.repository, Evaluator(FakeJudge(frozenset({"case-2"}))))

        self.assertTrue(await worker.process_next())

        self.assertEqual(
            self.repository.get_run(run_id).status, RunStatus.COMPLETED_WITH_ERRORS
        )
        results = self.repository.get_results(run_id)
        self.assertEqual(
            [result.case_id for result in results], ["case-1", "case-2", "case-3"]
        )
        self.assertEqual(results[0].score, 1.0)
        self.assertIsNone(results[1].score)
        self.assertIsNone(results[1].reasoning)
        self.assertTrue(results[1].error and "provider failed" in results[1].error)
        self.assertEqual(results[2].score, 1.0)

    async def test_all_provider_failures_fail_the_run(self) -> None:
        case_ids = ("case-1", "case-2")
        run_id = self.make_run(Metric.SEMANTIC_CORRECTNESS, case_ids)
        worker = Worker(self.repository, Evaluator(FakeJudge(frozenset(case_ids))))

        self.assertTrue(await worker.process_next())

        run = self.repository.get_run(run_id)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(run.error, "all evaluation cases failed")
        results = self.repository.get_results(run_id)
        self.assertEqual([result.case_id for result in results], list(case_ids))
        self.assertTrue(all(result.score is None for result in results))
        self.assertTrue(all(result.error for result in results))

    async def test_infrastructure_failure_fails_run(self) -> None:
        run_id = self.make_run(Metric.SEMANTIC_CORRECTNESS)
        worker = Worker(self.repository, Evaluator(FakeJudge()))

        with patch.object(
            self.repository,
            "record_result",
            side_effect=sqlite3.OperationalError("database is unavailable"),
        ):
            self.assertTrue(await worker.process_next())

        run = self.repository.get_run(run_id)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(run.error, "internal error")


if __name__ == "__main__":
    unittest.main()
