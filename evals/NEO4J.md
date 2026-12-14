# Neo4j parity check

*Run 2026-12-14T15:00:17+00:00 on commit `0416095` against `neo4j+s://<instance>.databases.neo4j.io` with `uv run --extra neo4j python -m happygut_mcp.neo4j_check`. Approved seeds only; no patient data.*

The foodgraph MCP server can read the knowledge graph from Neo4j (`HAPPYGUT_GRAPH_BACKEND=neo4j`) or build it in memory from the reviewed seeds. This check asks both the same questions.

| Check | Compared | Mismatches | Median Neo4j query |
|---|---|---|---|
| `search_dish`: top dish for every stored name | 701 names | 0 | 197.7 ms |
| `get_components`: levels, ingredients, alternatives | 109 dishes | 0 | 180.2 ms |
| `explain_verdict_path`: rules, order, sources, quotes | 763 dish × profile pairs | 0 | 362.4 ms |

**Result: Neo4j gives the same answers as the seeds.**

Query times include the network round trip to the database. The live app keeps its in-memory copy of the same graph for speed; Neo4j serves AI clients through the MCP server.
