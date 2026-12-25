import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from openeval.api import create_app
from openeval.config import Settings

CASE = {
    "id": "case-1",
    "input": "Capital of France?",
    "actual_output": "Paris",
    "expected_output": "Paris",
}


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        settings = Settings(db_path=Path(self.directory.name) / "test.sqlite3")
        self.client = TestClient(create_app(settings))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_health(self) -> None:
        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})

    def test_create_and_read_dataset(self) -> None:
        response = self.client.post("/datasets", json={"name": "smoke", "cases": [CASE]})
        self.assertEqual(response.status_code, 201)
        dataset = response.json()
        self.assertEqual(self.client.get(f"/datasets/{dataset['id']}").json(), dataset)

    def test_duplicate_case_ids_rejected(self) -> None:
        response = self.client.post("/datasets", json={"name": "bad", "cases": [CASE, CASE]})
        self.assertEqual(response.status_code, 422)

    def test_unknown_dataset_rejected(self) -> None:
        response = self.client.post(
            "/runs", json={"dataset_id": "missing", "metric": "exact_match"}
        )
        self.assertEqual(response.status_code, 404)

    def test_run_is_accepted_as_pending(self) -> None:
        dataset = self.client.post("/datasets", json={"name": "smoke", "cases": [CASE]}).json()
        response = self.client.post(
            "/runs", json={"dataset_id": dataset["id"], "metric": "exact_match"}
        )
        self.assertEqual(response.status_code, 202)
        run = response.json()
        self.assertEqual(run["status"], "pending")
        self.assertEqual(self.client.get(f"/runs/{run['id']}/results").json(), [])
        self.assertEqual(self.client.get("/runs").json(), [run])


if __name__ == "__main__":
    unittest.main()
