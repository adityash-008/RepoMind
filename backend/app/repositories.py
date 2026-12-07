import asyncio
import json
import os
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from kombu.exceptions import OperationalError
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from app import storage
from app.ingestion import normalize_url
from app.jobs import run_analysis
from app.storage import Analysis, Finding

router = APIRouter(prefix="/api/v1/repositories", tags=["repositories"])


class Submission(BaseModel):
    url: str = Field(max_length=256)
    validate_url = field_validator("url")(normalize_url)


def enabled():
    if not os.getenv("BROKER_URL"):
        raise HTTPException(503, "Start the ingestion stack to analyze repositories.")


def status(row: Analysis) -> dict:
    return {"id": row.id, "url": row.url, "state": row.state, "progress": row.progress,
            "error": row.error, "created_at": row.created_at.isoformat()}


def load(db, job_id):
    row = db.get(Analysis, str(job_id))
    if row is None:
        raise HTTPException(404, "Analysis not found.")
    return row


@router.post("/analyze", status_code=202)
def submit(body: Submission):
    enabled()
    with storage.Session.begin() as db:
        row = Analysis(url=body.url)
        db.add(row)
        db.flush()
        response = status(row)
        try:
            run_analysis.apply_async(args=[row.id], retry=False)
        except (OperationalError, OSError):
            row.state = "failed"
            row.error = "The task queue is unavailable."
    if row.state == "failed":
        raise HTTPException(503, "The task queue is unavailable.") from None
    return response


@router.get("")
def history(offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)):
    enabled()
    with storage.Session() as db:
        return [status(row) for row in db.scalars(select(Analysis).order_by(
            Analysis.created_at.desc(), Analysis.id.desc()).offset(offset).limit(limit))]


@router.get("/{job_id}/status")
def get_status(job_id: UUID):
    enabled()
    with storage.Session() as db:
        return status(load(db, job_id))


@router.get("/{job_id}")
def detail(job_id: UUID):
    enabled()
    with storage.Session() as db:
        row = load(db, job_id)
        return {**status(row), "summary": row.summary}


@router.get("/{job_id}/files")
def files(job_id: UUID, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)):
    enabled()
    with storage.Session() as db:
        row = load(db, job_id)
        if row.state != "completed":
            raise HTTPException(409, "File inventory is available after successful ingestion.")
        return {"total": row.summary["file_count"], "items": row.files[offset:offset + limit]}


@router.get("/{job_id}/findings")
def findings(job_id: UUID, kind: str | None = None, path: str | None = None,
             offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)):
    enabled()
    with storage.Session() as db:
        row = load(db, job_id)
        if row.state != "completed":
            raise HTTPException(409, "Findings are available after successful analysis.")
        if "static_analysis" not in row.summary:
            raise HTTPException(409, "Submit a new analysis to collect static findings.")
        filters = [Finding.analysis_id == row.id]
        if kind is not None:
            filters.append(Finding.kind == kind)
        if path is not None:
            filters.append(Finding.path == path)
        total = db.scalar(select(func.count()).select_from(Finding).where(*filters))
        page = db.scalars(select(Finding).where(*filters).order_by(Finding.ordinal)
                          .offset(offset).limit(limit))
        return {"commit_sha": row.summary["commit_sha"], "total": total,
                "items": [{"kind": f.kind, "path": f.path, **f.evidence} for f in page]}


@router.get("/{job_id}/events")
async def events(job_id: UUID):
    initial = await run_in_threadpool(get_status, job_id)

    async def stream():
        current = initial
        previous = None
        while True:
            if current != previous:
                yield "data: " + json.dumps(current) + "\n\n"
                if current["state"] in {"completed", "failed"}:
                    return
                previous = current
            await asyncio.sleep(0.5)
            current = await run_in_threadpool(get_status, job_id)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
