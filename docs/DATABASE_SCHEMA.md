# Storage design

The data profile exposes service names inside the Compose network. PostgreSQL (`postgres:5432`) initializes the `repomind` database and role. Neo4j (`neo4j:7687`) uses the built-in neo4j account. Qdrant (`qdrant:6333`) serves its HTTP API. Each uses its own named volume. Redis (`redis:6379`) is reserved for transient queue and cache data.

The ingestion overlay initializes the `analyses` table idempotently. Each submission gets its own UUID, canonical URL, UTC creation time, state, progress, worker attempt token and optional error. A successful transaction writes a JSON summary with the commit SHA and a bounded JSON file inventory. Source contents are discarded after scanning. SQLite is used for isolated tests. Future schema changes must migrate existing analysis rows.
