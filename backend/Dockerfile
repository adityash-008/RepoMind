FROM python:3.14-slim AS base
WORKDIR /srv/repomind
COPY pyproject.toml .
COPY app/__init__.py ./app/
RUN pip install --no-cache-dir . && useradd --system repomind
USER repomind
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM base AS worker
USER root
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
USER repomind
COPY app ./app

FROM base AS api
COPY app ./app
