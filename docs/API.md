# HTTP API

| Method | Path | Contract |
| --- | --- | --- |
| GET | /api/v1/health | HTTP 200 with `{"service":"repomind-api","status":"ok"}` while the API process can serve requests |
| GET | /api/docs | Interactive Swagger UI |
| GET | /api/openapi.json | Machine-readable API specification |

The health response describes API liveness. Inspect individual container health through Compose for database readiness. The browser treats failed requests, unexpected payloads and a five-second timeout as unavailable.
