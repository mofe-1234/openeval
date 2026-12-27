from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from openeval.config import Settings
from openeval.models import Dataset, DatasetCreate, EvaluationResult, Metric, Run, RunCreate
from openeval.repository import NotFoundError, Repository


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    repository = Repository(settings.db_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        repository.initialize()
        yield

    app = FastAPI(title="OpenEval", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(NotFoundError)
    async def not_found(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/metrics")
    def metrics() -> list[Metric]:
        return list(Metric)

    @app.post("/datasets", status_code=201)
    def create_dataset(data: DatasetCreate) -> Dataset:
        return repository.create_dataset(data)

    @app.get("/datasets/{dataset_id}")
    def get_dataset(dataset_id: str) -> Dataset:
        return repository.get_dataset(dataset_id)

    @app.post("/runs", status_code=202)
    def create_run(data: RunCreate) -> Run:
        return repository.create_run(data)

    @app.get("/runs")
    def list_runs() -> list[Run]:
        return repository.list_runs()

    @app.get("/runs/{run_id}")
    def get_run(run_id: str) -> Run:
        return repository.get_run(run_id)

    @app.get("/runs/{run_id}/results")
    def get_results(run_id: str) -> list[EvaluationResult]:
        return repository.get_results(run_id)

    return app


app = create_app()
