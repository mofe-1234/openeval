from dataclasses import dataclass
from os import getenv
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path = Path("data/openeval.sqlite3")
    poll_interval: float = 0.5
    fake_failure_cases: frozenset[str] = frozenset()

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_path=Path(getenv("DATABASE_PATH", "data/openeval.sqlite3")),
            poll_interval=float(getenv("WORKER_POLL_INTERVAL", "0.5")),
            fake_failure_cases=frozenset(
                case_id.strip()
                for case_id in getenv("FAKE_FAILURE_CASES", "").split(",")
                if case_id.strip()
            ),
        )
