# OpenEval — Engineering sprint

OpenEval is an intentionally small, API-first evaluation service. This is the
existing codebase for a simulated engineering team. It accepts a dataset of
pre-generated responses, queues an evaluation run, and stores the results.
The fake semantic judge uses string similarity only: it is not a genuine
semantic evaluation and needs no API credentials.

## Quick start

Requirements: Python 3.11+ (3.12 recommended) and Git.

```sh
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
python -m pytest -q
```

Alternatively, if you use uv: `uv sync --extra dev`, then prefix Python
and pytest commands with `uv run`.

Start two terminals from the project directory with the environment activated.

```sh
# Terminal 1
uvicorn openeval.api:app --port 8000

# Terminal 2
python -m openeval.worker
```

Visit http://127.0.0.1:8000/docs for the API. Register the example dataset
using `POST /datasets`, then copy its returned ID into `POST /runs`:

```json
{"dataset_id": "paste-id-here", "metric": "semantic_correctness"}
```

Retrieve status from `GET /runs/{run_id}` and results from
`GET /runs/{run_id}/results`. The API responds with HTTP 202 for accepted runs.
Exact-match evaluations do not invoke the fake provider.

You can also use Docker Compose:

```sh
docker compose up --build
```

The API is bound to loopback because this starter is a local development
service, not a hardened network-facing deployment. The API and worker share
a SQLite database. Use one worker for this baseline; automated interrupted-job
recovery is not implemented yet. No external cloud or broker is required.

## Configuration

| Environment variable | Default | Purpose |
|---|---|---|
| DATABASE_PATH | data/openeval.sqlite3 | Shared SQLite file |
| WORKER_POLL_INTERVAL | 0.5 | Idle polling interval in seconds |
| FAKE_FAILURE_CASES | empty | Comma-separated case IDs that trigger provider errors |

Set the same database path on API and worker. To intentionally reproduce a
provider failure when running locally, start the worker with
`FAKE_FAILURE_CASES=case-2 python -m openeval.worker`.

## Codebase

- `src/openeval/api.py`: HTTP boundary and request handling
- `src/openeval/models.py`: request, domain and response data structures
- `src/openeval/repository.py`: persistence and queue operations
- `src/openeval/evaluator.py`: metric execution
- `src/openeval/providers.py`: provider contract and offline implementation
- `src/openeval/worker.py`: background run processing
- `tests/`: baseline API, evaluator and worker tests
- `tickets/`: the currently assigned ticket

## Team workflow

1. Run the baseline test suite before making changes. Record the result.
2. Read the assigned ticket and clarify any ambiguity.
3. Create a short-lived branch, reproduce the issue and implement a
   proportionate change.
4. Add focused regression tests and execute the entire suite. Inspect your diff.
5. Write a PR description detailing the change, test evidence and limitations.

Useful local checks:

```sh
python -m pytest -q
python -m unittest discover -s tests -v
ruff check src tests
mypy src
git diff --check
```

CI currently runs tests; linting and typing are suggested local checks, not
mandatory CI gates. Existing design choices are not sacred, but avoid unrelated
improvements in a ticket.

For this exercise, AI assistance is permitted. You own the code and should
be able to explain, test and debug every change.

The current ticket is [EVAL-101](tickets/EVAL-101.md).
