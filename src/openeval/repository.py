import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from openeval.models import (
    Dataset,
    DatasetCreate,
    EvaluationResult,
    Run,
    RunCreate,
    RunStatus,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    cases_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL REFERENCES datasets(id),
    metric TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    error TEXT
);
CREATE TABLE IF NOT EXISTS results (
    run_id TEXT NOT NULL REFERENCES runs(id),
    case_id TEXT NOT NULL,
    score REAL,
    reasoning TEXT,
    error TEXT,
    PRIMARY KEY (run_id, case_id)
);
CREATE INDEX IF NOT EXISTS ix_runs_status_created ON runs(status, created_at);
"""


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class NotFoundError(Exception):
    """A requested resource does not exist."""


class Repository:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)

    def create_dataset(self, data: DatasetCreate) -> Dataset:
        dataset = Dataset(
            id=str(uuid4()), name=data.name, cases=data.cases, created_at=datetime.now(UTC)
        )
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO datasets VALUES (?, ?, ?, ?)",
                (
                    dataset.id,
                    dataset.name,
                    json.dumps([case.model_dump() for case in dataset.cases]),
                    dataset.created_at.isoformat(),
                ),
            )
        return dataset

    def get_dataset(self, dataset_id: str) -> Dataset:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT * FROM datasets WHERE id = ?", (dataset_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("dataset not found")
        return Dataset(
            id=row["id"],
            name=row["name"],
            cases=json.loads(row["cases_json"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def create_run(self, data: RunCreate) -> Run:
        self.get_dataset(data.dataset_id)
        now = utc_now()
        run = Run(
            id=str(uuid4()),
            dataset_id=data.dataset_id,
            metric=data.metric,
            status=RunStatus.PENDING,
            created_at=datetime.fromisoformat(now),
            updated_at=datetime.fromisoformat(now),
        )
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    run.id,
                    run.dataset_id,
                    run.metric,
                    run.status,
                    now,
                    now,
                    None,
                ),
            )
        return run

    def get_run(self, run_id: str) -> Run:
        with self.connection() as connection:
            row = connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise NotFoundError("run not found")
        return Run.model_validate(dict(row))

    def list_runs(self) -> list[Run]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM runs ORDER BY created_at DESC, id DESC"
            ).fetchall()
        return [Run.model_validate(dict(row)) for row in rows]

    def claim_next(self) -> Run | None:
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT id FROM runs WHERE status = ? ORDER BY created_at, id LIMIT 1",
                (RunStatus.PENDING,),
            ).fetchone()
            if row is None:
                return None
            run_id = row["id"]
            connection.execute(
                "UPDATE runs SET status = ?, updated_at = ? WHERE id = ?",
                (RunStatus.RUNNING, utc_now(), run_id),
            )
        return self.get_run(run_id)

    def finish_run(self, run_id: str, status: RunStatus, error: str | None = None) -> None:
        with self.connection() as connection:
            connection.execute(
                "UPDATE runs SET status = ?, updated_at = ?, error = ? WHERE id = ?",
                (status, utc_now(), error, run_id),
            )

    def record_result(self, run_id: str, result: EvaluationResult) -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO results VALUES (?, ?, ?, ?, ?)",
                (run_id, result.case_id, result.score, result.reasoning, result.error),
            )

    def get_results(self, run_id: str) -> list[EvaluationResult]:
        self.get_run(run_id)
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT case_id, score, reasoning, error FROM results "
                "WHERE run_id = ? ORDER BY case_id",
                (run_id,),
            ).fetchall()
        return [EvaluationResult.model_validate(dict(row)) for row in rows]
