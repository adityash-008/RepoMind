# HTTP API

| Method | Path | Contract |
| --- | --- | --- |
| GET | /api/v1/health | HTTP 200 with `{"service":"repomind-api","status":"ok"}` while the API process can serve requests |
| GET | /api/docs | Interactive Swagger UI |
| GET | /api/openapi.json | Machine-readable API specification |
| POST | /api/v1/repositories/analyze | Submit `{"url":"https://github.com/owner/repository"}`. Returns HTTP 202 with the queued analysis ID. |
| GET | /api/v1/repositories | Recent analyses, newest first. Supports offset and limit (default 25, maximum 100). |
| GET | /api/v1/repositories/{id}/status | Current state, progress percentage, normalized URL, creation time and any failure message. |
| GET | /api/v1/repositories/{id}/events | SSE with an immediate status snapshot, subsequent observed changes and a final completed or failed snapshot. Reconnecting returns the current state. |
| GET | /api/v1/repositories/{id} | Status and completed inventory summary, including SHA, directories, language file counts, frameworks, line count and duration in seconds. |
| GET | /api/v1/repositories/{id}/files | UTF-8 file inventory with path, language, byte and line counts. Supports offset and limit (default 100, maximum 500). |

Repository operations require the ingestion configuration. Invalid URLs or pagination return 422, unknown analysis IDs return 404, and inventory access before completion returns 409. A disabled ingestion stack or unreachable broker returns 503. A clone or scan failure appears in the analysis state after submission.

The health response describes API liveness. Inspect individual container health through Compose for database readiness. The browser treats failed requests, unexpected payloads and a five-second timeout as unavailable.
