from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class Metric(StrEnum):
    EXACT_MATCH = "exact_match"
    SEMANTIC_CORRECTNESS = "semantic_correctness"


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class Case(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    input: str = Field(min_length=1, max_length=20_000)
    actual_output: str = Field(max_length=20_000)
    expected_output: str = Field(max_length=20_000)


class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    cases: list[Case] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique_case_ids(self) -> "DatasetCreate":
        ids = [case.id for case in self.cases]
        if len(ids) != len(set(ids)):
            raise ValueError("case IDs must be unique within a dataset")
        return self


class Dataset(BaseModel):
    id: str
    name: str
    cases: list[Case]
    created_at: datetime


class RunCreate(BaseModel):
    dataset_id: str
    metric: Metric


class Run(BaseModel):
    id: str
    dataset_id: str
    metric: Metric
    status: RunStatus
    created_at: datetime
    updated_at: datetime
    error: str | None = None


class EvaluationResult(BaseModel):
    case_id: str
    score: float | None = None
    reasoning: str | None = None
    error: str | None = None
