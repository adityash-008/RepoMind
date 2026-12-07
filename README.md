# RepoMind

RepoMind inventories public GitHub repositories at a specific commit and parses Python, JavaScript and TypeScript with Tree-sitter. Submit a URL to inspect declarations, imports, call sites and supported FastAPI and Express route registrations. Each finding carries a repository-relative path and source line range. The roadmap adds a queryable architecture graph and source-cited answers.

```mermaid
flowchart LR
  Browser --> Web["React + Tailwind"]
  Web --> Proxy["Vite locally / Nginx in Compose"]
  Proxy --> API["FastAPI /api/v1"]
  API --> PostgreSQL
  API --> Redis --> Worker["Celery / bounded Git scan"]
  Worker --> PostgreSQL
```

## Run locally

Use Python 3.13 or 3.14 and Node 22.12+ from the Node 22 series. From the project root in PowerShell, run the API in one terminal:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Start the frontend in another terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open the URL printed by Vite (normally http://localhost:5173). The workspace checks the API on load. Use **Check again** to refresh and **API reference** to inspect the contract. For an offline check, stop the local API and retry. Restart it and retry to confirm recovery.

## Run with Docker Compose

### Repository ingestion

Use Docker Compose 2.24.4+ and Linux containers. If this is a fresh checkout, copy `.env.example` to `.env` and set a unique `POSTGRES_PASSWORD`. Keep the existing password if the PostgreSQL volume is already initialized.

```powershell
docker compose -f docker-compose.yml -f docker-compose.ingestion.yml up --build -d --wait
```

Open the configured web port (8080 by default, 8081 in this checkout), enter a public GitHub URL and select **Analyze**. The page URL includes the analysis ID so you can revisit it after a refresh. Use the API reference to inspect the paginated file inventory. Stop the stack with the same two Compose files and the `stop` command.

The ingestion configuration starts PostgreSQL, Redis and a single non-root worker alongside the API and web server. An initialization service creates the analysis table. Neo4j and Qdrant remain optional. The native frontend can also connect to the Compose API through its existing Vite proxy.

Select a category under **Source evidence** on a completed analysis to open its first page of findings. Match the reported path and inclusive line range against the recorded Git commit. Use the API's `path`, `kind`, `offset` and `limit` parameters to narrow or page the result. Analyses created before Phase 3 retain their original inventory. Submit the URL again to collect findings at the current default-branch commit.

### Health-only workspace

```powershell
docker compose up --build -d --wait
```

Open http://localhost:8080. The web service proxies API requests to FastAPI. To start all four data services, copy `.env.example` to `.env` if you have no local credentials file, set unique passwords (at least eight characters for Neo4j), then run:

```powershell
docker compose --profile data up --build -d --wait
docker compose --profile data ps
```

`WEB_PORT` and `API_PORT` default to 8080 and 8000. `POSTGRES_PASSWORD` and `NEO4J_PASSWORD` initialize new data volumes. Keep those credentials for subsequent starts. Use `docker compose --profile data stop` to stop the stack and preserve its data. The native development setup requires only the frontend and API. Allow several GB of Docker disk space and memory for the full data profile. Neo4j alone is configured with up to 512 MiB heap and 256 MiB page cache.

## Verify

Run these from the respective directories:

```powershell
# backend
.\.venv\Scripts\python -m pytest -q
# frontend
npm.cmd test
npm.cmd run build
```

The [API contract](docs/API.md), [architecture](docs/ARCHITECTURE.md), [data model](docs/DATABASE_SCHEMA.md), [retrieval design](docs/RAG_PIPELINE.md) and [security boundaries](docs/SECURITY.md) describe the foundation and planned analysis pipeline. [Evaluation](docs/EVALUATION.md) lists available tests and future benchmarks. [Project status](PROJECT_STATUS.md) records verified results and limitations. The [roadmap](docs/ROADMAP.md) defines the approval gates.
