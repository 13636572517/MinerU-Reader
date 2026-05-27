import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class JobStatus(str, Enum):
    PENDING = "pending"
    PARSING = "parsing"
    TRANSLATING = "translating"
    DONE = "done"
    ERROR = "error"


@dataclass
class Job:
    task_id: str
    filename: str
    status: JobStatus = JobStatus.PENDING
    progress: int = 0
    message: str = ""
    en_markdown: Optional[str] = None
    zh_markdown: Optional[str] = None
    output_dir: Optional[str] = None
    error: Optional[str] = None
    checkpoint_pages: int = 0


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    def create(self, filename: str, task_id: str = None) -> Job:
        if task_id is None:
            task_id = str(uuid.uuid4())
        job = Job(task_id=task_id, filename=filename)
        self._jobs[task_id] = job
        return job

    def get(self, task_id: str) -> Optional[Job]:
        return self._jobs.get(task_id)

    def update(self, task_id: str, **kwargs) -> None:
        job = self._jobs.get(task_id)
        if job is None:
            return
        for key, value in kwargs.items():
            setattr(job, key, value)


job_store = JobStore()
