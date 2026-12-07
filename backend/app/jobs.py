import logging
import os
from uuid import uuid4

from celery import Celery
from sqlalchemy import select, update

from app import storage
from app.ingestion import IngestionError, ingest
from app.storage import Analysis

celery = Celery("repomind", broker=os.getenv("BROKER_URL", "redis://localhost:6379/0"))
celery.conf.update(task_ignore_result=True, task_acks_late=True, worker_prefetch_multiplier=1,
                   task_reject_on_worker_lost=True, task_serializer="json", accept_content=["json"],
                   broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 3,
                                             "max_retries": 0, "visibility_timeout": 300})


class Superseded(Exception):
    pass


@celery.task(bind=True, name="repomind.ingest")
def run_analysis(self, job_id: str) -> None:
    attempt = str(uuid4())
    with storage.Session.begin() as db:
        claim = db.execute(update(Analysis).where(
            Analysis.id == job_id, Analysis.state.in_(("queued", "running"))
        ).values(state="running", attempt=attempt, progress=1))
        if not claim.rowcount:
            # The broker can deliver before the submitting transaction commits.
            if db.get(Analysis, job_id) is None and self.request.retries < 5:
                raise self.retry(countdown=2, max_retries=5)
            return
        url = db.scalar(select(Analysis.url).where(Analysis.id == job_id))

    def save(**values):
        with storage.Session.begin() as db:
            result = db.execute(update(Analysis).where(
                Analysis.id == job_id, Analysis.attempt == attempt
            ).values(**values))
            if not result.rowcount:
                raise Superseded()

    try:
        result = ingest(url, lambda percent: save(progress=percent))
        files = result.pop("files")
        save(state="completed", progress=100, summary=result, files=files)
    except Superseded:
        return
    except IngestionError as exc:
        save(state="failed", error=str(exc))
    except Exception:
        logging.getLogger(__name__).exception("Ingestion failed for %s", job_id)
        save(state="failed", error="The worker could not complete this analysis.")
