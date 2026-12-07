# Evaluation

Pytest exercises the live ASGI application's health response and generated API documentation. Vitest checks the client against a healthy payload, an HTTP failure and an unexpected identity. The frontend build separately checks TypeScript and bundles deployable assets.

Ingestion tests build a temporary Git fixture with known contents, including a symlink entry, a binary and excluded paths. They exercise the real Git object scanner, HTTP endpoints and worker task, replacing network cloning and broker delivery in the fixture tests. Assertions cover progress, cleanup on success and failure, terminal SSE, pagination, URL rejection, broker failure and duplicate delivery. A separate Compose smoke check covers the public GitHub clone and queue.

Later phases will use annotated symbols, dependencies and endpoints, then compare graph-enhanced and vector-only retrieval on the same questions. See PROJECT_STATUS.md for the current execution record.

The five-file Phase 3 fixture under `backend/tests/fixtures/static` covers Python, JavaScript, TypeScript and TSX. The exact-set assertions matched 8/8 annotated declarations, 5/5 import declarations (including three internal target paths), and 2/2 literal routes. The unrelated receiver and dynamic path produced zero additional routes. These counts apply to this fixture. Additional tests exercise CommonJS, monorepo package resolution, syntax errors, extraction limits, atomic job publication, filtered pagination and older inventory-only results.
