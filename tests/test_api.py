import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from openeval.api import create_app
from openeval.config import Settings
from openeval.evaluator import Evaluator
from openeval.providers import FakeJudge
from openeval.repository import Repository
from openeval.worker import Worker

CASE = {
    "id": "case-1",
    "input": "Capital of France?",
    "actual_output": "Paris",
    "expected_output": "Paris",
}


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(db_path=tmp_path / "test.sqlite3")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def repository(settings: Settings) -> Repository:
    repository = Repository(settings.db_path)
    repository.initialize()
    return repository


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


def test_partial_failure_status_and_results_are_exposed(
    client: TestClient, repository: Repository
) -> None:
    cases = [
        CASE,
        {**CASE, "id": "case-2"},
        {**CASE, "id": "case-3"},
    ]
    dataset = client.post("/datasets", json={"name": "smoke", "cases": cases}).json()
    run = client.post(
        "/runs", json={"dataset_id": dataset["id"], "metric": "semantic_correctness"}
    ).json()

    worker = Worker(repository, Evaluator(FakeJudge(frozenset({"case-2"}))))
    assert asyncio.run(worker.process_next()) is True

    assert client.get(f"/runs/{run['id']}").json()["status"] == "completed_with_errors"
    results = client.get(f"/runs/{run['id']}/results").json()
    assert [result["case_id"] for result in results] == ["case-1", "case-2", "case-3"]
    assert results[0]["score"] == 1.0
    assert results[1]["score"] is None
    assert results[1]["reasoning"] is None
    assert "provider failed" in results[1]["error"]
    assert results[2]["score"] == 1.0
