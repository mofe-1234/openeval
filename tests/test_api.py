import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from openeval.api import create_app
from openeval.config import Settings

CASE = {
    "id": "case-1",
    "input": "Capital of France?",
    "actual_output": "Paris",
    "expected_output": "Paris",
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    with tempfile.TemporaryDirectory() as directory:
        settings = Settings(db_path=Path(directory) / "test.sqlite3")
        with TestClient(create_app(settings)) as client:
            yield client


def test_health(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}


def test_create_and_read_dataset(client: TestClient) -> None:
    response = client.post("/datasets", json={"name": "smoke", "cases": [CASE]})
    assert response.status_code == 201
    dataset = response.json()
    assert client.get(f"/datasets/{dataset['id']}").json() == dataset


def test_duplicate_case_ids_rejected(client: TestClient) -> None:
    response = client.post("/datasets", json={"name": "bad", "cases": [CASE, CASE]})
    assert response.status_code == 422


def test_unknown_dataset_rejected(client: TestClient) -> None:
    response = client.post(
        "/runs", json={"dataset_id": "missing", "metric": "exact_match"}
    )
    assert response.status_code == 404


def test_run_is_accepted_as_pending(client: TestClient) -> None:
    dataset = client.post("/datasets", json={"name": "smoke", "cases": [CASE]}).json()
    response = client.post(
        "/runs", json={"dataset_id": dataset["id"], "metric": "exact_match"}
    )
    assert response.status_code == 202
    run = response.json()
    assert run["status"] == "pending"
    assert client.get(f"/runs/{run['id']}/results").json() == []
    assert client.get("/runs").json() == [run]
