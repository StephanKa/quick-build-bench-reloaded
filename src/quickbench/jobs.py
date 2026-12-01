from __future__ import annotations

import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from quickbench.db import get_job, recover_jobs, save_job, update_job


class JobManager:
    def __init__(self, executor: ThreadPoolExecutor, database: str) -> None:
        self._executor = executor
        self._database = database
        recover_jobs(database)

    def submit(self, function: Callable[..., Any], *args: Any, _report_progress: bool = False, **kwargs: Any) -> str:
        job_id = uuid.uuid4().hex
        save_job(self._database, job_id, "queued")

        def execute() -> Any:
            update_job(self._database, job_id, "running")
            if _report_progress:
                kwargs["on_progress"] = lambda message: update_job(self._database, job_id, "running", progress=message)
            try:
                result = function(*args, **kwargs)
            except Exception as exc:
                update_job(self._database, job_id, "error", error=str(exc))
                raise
            update_job(self._database, job_id, "done", result=result)
            return result

        try:
            self._executor.submit(execute)
        except RuntimeError as exc:
            update_job(self._database, job_id, "error", error=str(exc))
            raise
        return job_id

    def status(self, job_id: str) -> dict[str, Any] | None:
        return get_job(self._database, job_id)
