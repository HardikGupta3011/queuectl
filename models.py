from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional
import uuid
ISO_FMT = "%Y-%m-%dT%H:%M:%SZ"
def now_iso():
    return datetime.utcnow().strftime(ISO_FMT)
@dataclass
class Job:
    id: str
    command: str
    state: str = "pending"
    attempts: int = 0
    max_retries: int = 3
    created_at: str = None
    updated_at: str = None
    run_at: Optional[str] = None
    last_exit_code: Optional[int] = None
    output: Optional[str] = None
    timeout: Optional[int] = None
    priority: int = 0
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = now_iso()
        if self.updated_at is None:
            self.updated_at = self.created_at
        if self.run_at is None:
            self.run_at = self.created_at
    def to_dict(self):
        return asdict(self)
    @staticmethod
    def new(command: str, job_id: Optional[str]=None, max_retries: int=3, timeout: Optional[int]=None, priority: int=0):
        return Job(id=job_id or str(uuid.uuid4()), command=command, max_retries=max_retries, timeout=timeout, priority=priority)
