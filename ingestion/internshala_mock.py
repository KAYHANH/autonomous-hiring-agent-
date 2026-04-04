from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class MockInternshalaService:
    def __init__(self, dataset_path: str | Path) -> None:
        self.dataset_path = Path(dataset_path)
        self.dataset_path.parent.mkdir(parents=True, exist_ok=True)
        self._jobs = self._load_jobs()

    def _load_jobs(self) -> list[dict[str, Any]]:
        return json.loads(self.dataset_path.read_text(encoding="utf-8"))

    def list_jobs(self, query: str | None = None, location: str | None = None) -> list[dict[str, Any]]:
        jobs = self._jobs
        if query:
            query_lower = query.lower()
            jobs = [
                job
                for job in jobs
                if query_lower in job["title"].lower() or query_lower in job["description"].lower()
            ]
        if location:
            location_lower = location.lower()
            jobs = [job for job in jobs if location_lower in job["location"].lower()]
        return jobs

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        for job in self._jobs:
            if job["id"] == job_id:
                return job
        return None

    def seed_jobs(self, store: Any) -> None:
        for job in self._jobs:
            store.upsert_job(job)

