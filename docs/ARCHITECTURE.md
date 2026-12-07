# Architecture

The browser calls the same-origin health endpoint through the Vite proxy in development or Nginx in the container build. A single public origin avoids environment-specific client URLs. FastAPI owns the API contract and generates OpenAPI. Request logs carry the route template and status.

The ingestion Compose overlay connects FastAPI and Celery to PostgreSQL. Redis carries job IDs. The basic workspace can run independently. Future phases use Neo4j for traversable structure and Qdrant for searchable chunks.

## Ingestion path

The API normalizes the GitHub URL and enqueues an analysis. The worker creates a temporary bare clone of the default branch, enumerates regular blobs and reads eligible UTF-8 text. It detects languages by extension and selected frameworks by manifest declarations. PostgreSQL stores state transitions and a final inventory keyed by the analysis UUID. A worker attempt token guards against stale writes after redelivery. Results become visible in one transaction. The browser subscribes to a same-origin SSE endpoint that samples persisted progress twice per second.
