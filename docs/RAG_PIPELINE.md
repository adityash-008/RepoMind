# Planned retrieval pipeline

Phase 6 will form semantic chunks around parsed functions and classes, retain repository, commit, path and line ranges, embed the chunks and index them in Qdrant. At query time, matching chunks seed a bounded Neo4j neighborhood traversal. The configured model will receive evidence and cite file and line ranges. Insufficient evidence should produce an explicit uncertainty response.

The foundation runs without embeddings, GPU access or provider credentials. Retrieval quality measurements begin when the retrieval implementation and evaluation fixtures are available.
