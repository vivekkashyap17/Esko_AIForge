"""In-memory job store + audit trail (no database, see CLAUDE.md §8).

Each job keeps its files in `<DATA_DIR>/jobs/<job_id>/`:
artwork.pdf, email.txt, spec.xlsx (optional), pages/*.png, exports/*.

Example:
    >>> from app.store import store
    >>> job = store.create_job("Hi team …", b"%PDF-1.4 …", "art.pdf")
    >>> store.set_status(job.job_id, "parsing", 10, "Reading artwork")
    >>> store.add_audit(job.job_id, "user", "row_accepted", row_id="R1")
"""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .config import get_settings
from .schemas import ArtworkModel, Brief, JobStatus, SpecSheet


@dataclass
class AuditEntry:
    ts: str
    actor: str                 # "ai" | "rule" | "user" | "system"
    action: str                # "analysis_done", "row_accepted", "row_edited", "answer", …
    row_id: Optional[str] = None
    detail: str = ""


@dataclass
class Job:
    job_id: str
    job_dir: Path
    email_text: str
    artwork_path: Path
    artwork_name: str
    spec_path: Optional[Path] = None
    status: JobStatus = None  # type: ignore[assignment]
    artwork: Optional[ArtworkModel] = None
    spec: Optional[SpecSheet] = None
    brief: Optional[Brief] = None
    audit: list[AuditEntry] = field(default_factory=list)
    base_warnings: list[str] = field(default_factory=list)   # step failures + spec warnings

    @property
    def pages_dir(self) -> Path:
        return self.job_dir / "pages"

    @property
    def exports_dir(self) -> Path:
        return self.job_dir / "exports"


class JobStore:
    """Thread-safe dict of jobs. Files go to disk, models stay in memory."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.RLock()

    def create_job(self, email_text: str, artwork_bytes: bytes, artwork_name: str,
                   spec_bytes: bytes | None = None) -> Job:
        job_id = uuid.uuid4().hex[:12]
        job_dir = get_settings().jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        artwork_path = job_dir / "artwork.pdf"
        artwork_path.write_bytes(artwork_bytes)
        (job_dir / "email.txt").write_text(email_text, encoding="utf-8")
        spec_path = None
        if spec_bytes:
            spec_path = job_dir / "spec.xlsx"
            spec_path.write_bytes(spec_bytes)
        job = Job(job_id=job_id, job_dir=job_dir, email_text=email_text,
                  artwork_path=artwork_path, artwork_name=artwork_name, spec_path=spec_path,
                  status=JobStatus(job_id=job_id, step="parsing", progress=0,
                                   message="Waiting to start"))
        with self._lock:
            self._jobs[job_id] = job
        self.add_audit(job_id, "user", "job_created", detail=artwork_name)
        return job

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def set_status(self, job_id: str, step: str, progress: int, message: str = "") -> None:
        with self._lock:
            job = self._jobs[job_id]
            job.status = JobStatus(job_id=job_id, step=step,
                                   progress=max(0, min(100, progress)), message=message)

    def set_artwork(self, job_id: str, artwork: ArtworkModel) -> None:
        with self._lock:
            self._jobs[job_id].artwork = artwork

    def set_brief(self, job_id: str, brief: Brief) -> None:
        with self._lock:
            self._jobs[job_id].brief = brief

    def add_audit(self, job_id: str, actor: str, action: str,
                  row_id: str | None = None, detail: str = "") -> AuditEntry:
        entry = AuditEntry(ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           actor=actor, action=action, row_id=row_id, detail=detail)
        with self._lock:
            self._jobs[job_id].audit.append(entry)
        return entry

    def audit_for_row(self, job_id: str, row_id: str) -> list[AuditEntry]:
        with self._lock:
            return [e for e in self._jobs[job_id].audit if e.row_id == row_id]

    def drop(self, job_id: str) -> None:
        """Forget a job (e.g. its upload was not a usable PDF)."""
        with self._lock:
            self._jobs.pop(job_id, None)

    def clear(self) -> None:
        """Drop all jobs from memory (tests). Files on disk are left alone."""
        with self._lock:
            self._jobs.clear()


store = JobStore()
