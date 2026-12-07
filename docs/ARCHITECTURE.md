# Architecture

The browser calls the same-origin health endpoint through the Vite proxy in development or Nginx in the container build. A single public origin avoids environment-specific client URLs. FastAPI owns the API contract and generates OpenAPI. Request logs carry the route template and status.

The Compose data profile provisions stores independently of the API so the basic workspace remains lightweight. Redis will carry Celery jobs. PostgreSQL will own analysis state. Neo4j will store traversable structure and Qdrant will store searchable source chunks. Clients and worker dependencies enter when their corresponding phase first uses them.

## Planned ingestion path

A validated GitHub URL creates an analysis record. An isolated worker fetches a bounded snapshot at a recorded commit, scans eligible files and cleans up its temporary directory. Deterministic parsers will extract evidence before graph construction and retrieval. The browser will follow job progress through the API.
