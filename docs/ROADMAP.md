# Implementation roadmap

Each phase ends with documented checks, an updated PROJECT_STATUS.md and owner approval before the next phase begins.

| Phase | Deliverable | Acceptance check |
| --- | --- | --- |
| 1 · Foundation | Independently runnable React and FastAPI apps, live health view, optional database stack, initial docs | Test health contract and error handling, build production assets, verify service configuration |
| 2 · Repository ingestion | Validate public GitHub URLs, queue bounded clones, scan safe files, record commit SHA and stream progress | Fixture analyses track progress and cleanup on success and failure |
| 3 · Static analysis | Parse JS, TS and Python with Tree-sitter, extract symbols, imports, calls and routes | Compare file and line evidence against known fixtures |
| 4 · Knowledge graph | Populate Neo4j with stable identities, dependency edges and evidence-based classifications | Repeat imports without duplicates and verify traversal and cycle queries |
| 5 · Visualization | Dashboard, architecture and source explorers using React Flow | Navigate actual analyzed files and inspect evidence from graph nodes |
| 6 · AI intelligence | Chunk source, embed in Qdrant, enrich retrieval from Neo4j and answer with citations | Evaluate citation correctness and recall against vector-only retrieval |
| 7 · Advanced analysis | Request flows, architecture health reports and Markdown onboarding guides | Trace route and issue evidence back to fixture sources |
| 8 · Production readiness | Harden limits and isolation, benchmark, automate CI and document deployment | Publish reproducible test and benchmark results |

The first end-user MVP ends at phase 5: submit a repository and navigate its measured architecture. Retrieval, explanations, advanced reports and production deployment follow that milestone.
