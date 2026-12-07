# Architecture

The browser calls the same-origin health endpoint through the Vite proxy in development or Nginx in the container build. A single public origin avoids environment-specific client URLs. FastAPI owns the API contract and generates OpenAPI. Request logs carry the route template and status.

The ingestion Compose overlay connects FastAPI and Celery to PostgreSQL. Redis carries job IDs. The basic workspace can run independently. Future phases use Neo4j for traversable structure and Qdrant for searchable chunks.

## Ingestion path

During the scan, the worker feeds eligible blobs from the same Git commit to extension-selected Tree-sitter grammars. JS and TS share an extractor and TSX uses its own grammar. The Python extractor handles definitions, explicit exports, imports, calls and decorators. Named scopes and line ranges come from syntax nodes. Internal import candidates are matched against inventory paths after scanning. The worker writes the evidence, inventory, summary and terminal status in one transaction guarded by the active attempt token.

The supported subset includes named functions, bound JS arrow functions, classes, methods, simple dotted call targets, ES imports/exports, literal CommonJS requires, and Python imports and literal `__all__` entries. Route extraction recognizes literal paths registered directly on locally constructed FastAPI/APIRouter and Express app/router receivers. Express `use` references and FastAPI middleware decorators provide middleware candidates. A class declaring a literal `__tablename__` produces a labeled database model candidate.

Call targets are syntactic references. Mount prefixes, runtime dispatch, dynamic imports, complex receiver expressions, framework wrappers, and build-system path aliases may be unresolved. Relative JS imports and common Python package layouts use deterministic filename conventions. A target path is a candidate within the snapshot. Files with parser errors are reported and skipped. After 20,000 findings, the worker finishes the inventory and marks extraction as truncated.

The API normalizes the GitHub URL and enqueues an analysis. The worker creates a temporary bare clone of the default branch, enumerates regular blobs and reads eligible UTF-8 text. It detects languages by extension and selected frameworks by manifest declarations. PostgreSQL stores state transitions and a final inventory keyed by the analysis UUID. A worker attempt token guards against stale writes after redelivery. Results become visible in one transaction. The browser subscribes to a same-origin SSE endpoint that samples persisted progress twice per second.
