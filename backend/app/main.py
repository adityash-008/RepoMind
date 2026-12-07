import json
import logging
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel
from starlette.requests import Request
from app.repositories import router

app = FastAPI(title="RepoMind API", version="0.1.0", docs_url="/api/docs",
              redoc_url=None, openapi_url="/api/openapi.json")
app.include_router(router)


@app.middleware("http")
async def log_request(request: Request, call_next):
    response = await call_next(request)
    logging.getLogger("uvicorn.error").info(json.dumps({
        "event": "http_request", "method": request.method,
        "route": getattr(request.scope.get("route"), "path", None),
        "status": response.status_code,
    }))
    return response


class Health(BaseModel):
    service: Literal["repomind-api"] = "repomind-api"
    status: Literal["ok"] = "ok"


@app.get("/api/v1/health", tags=["operations"])
def health() -> Health:
    """Report API process liveness."""
    return Health()
