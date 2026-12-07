# Storage design

The data profile exposes service names inside the Compose network. PostgreSQL (`postgres:5432`) initializes the `repomind` database and role. Neo4j (`neo4j:7687`) uses the built-in neo4j account. Qdrant (`qdrant:6333`) serves its HTTP API. Each uses its own named volume. Redis (`redis:6379`) is reserved for transient queue and cache data.

The initial API is stateless. Phase 2 introduces metadata migrations for repository identity, analysis attempts, commit SHA and progress. Phase 4 introduces graph nodes for repositories, directories, files and symbols. Edges will record containment, definitions, imports and calls with provenance and verification status. Phase 6 introduces commit-scoped vector collections or payload filters.
