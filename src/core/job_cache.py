from __future__ import annotations

from typing import Any, Dict, Optional


JobState = Dict[str, Any]


class JobCache:
    """In-memory cache manager for background job progress."""

    def __init__(self) -> None:
        self._jobs: Dict[str, JobState] = {}

    @staticmethod
    def _default_state() -> JobState:
        return {
            "status": "pending",
            "total_rows": 0,
            "processed_rows": 0,
            "error_rows": 0,
            "message": "Queued for processing",
        }

    def init(self, job_id: str) -> JobState:
        """Create a new job entry with default values."""
        state = self._default_state()
        self._jobs[job_id] = state
        return state.copy()

    def update(self, job_id: str, **fields: Any) -> None:
        """Update fields for an existing job if present."""
        if job_id in self._jobs:
            self._jobs[job_id].update(fields)

    def get(self, job_id: str) -> Optional[JobState]:
        """Retrieve a job state copy to avoid external mutation."""
        job = self._jobs.get(job_id)
        return job.copy() if job is not None else None

    def delete(self, job_id: str) -> None:
        """Remove a job entry if it exists."""
        self._jobs.pop(job_id, None)

    def clear(self) -> None:
        """Remove all job entries."""
        self._jobs.clear()


job_cache = JobCache()
