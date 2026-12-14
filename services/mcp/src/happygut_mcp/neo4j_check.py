"""Check that the foodgraph MCP server gives the same answers from Neo4j as from the reviewed seeds.

    cd services/mcp
    uv run --extra neo4j python -m happygut_mcp.neo4j_check

Run it after ``python -m happygut_pipelines.neo4j_sync``. For every approved dish it asks both backends:

- ``search_dish`` for every stored name (English, Bangla, English-letter spellings): same top dish?
- ``get_components``: same component levels, ingredients and gentler alternatives?
- ``explain_verdict_path`` for the 7 evaluation profiles: same rules, in the same order, citing the same
  sources with the same quoted sentences?

Writes ``evals/neo4j.json`` and ``evals/NEO4J.md`` (counts, mismatches, median query time). Connection
settings as for the sync: ``NEO4J_URI``, ``NEO4J_USERNAME``, ``NEO4J_PASSWORD``, optional ``NEO4J_DATABASE``.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
from datetime import UTC, datetime

from happygut_engine import Diagnosis, DiseaseState, Profile
from happygut_pipelines.graph import MemoryGraph
from happygut_pipelines.neo4j_sync import ROOT, git_commit, load_env, safe_host

PROFILES = {
    "cd_remission": Profile(Diagnosis.CD, DiseaseState.REMISSION),
    "cd_flare": Profile(Diagnosis.CD, DiseaseState.FLARE),
    "cd_stricturing": Profile(Diagnosis.CD, DiseaseState.REMISSION, frozenset({"stricturing"})),
    "cd_remission_lactose": Profile(Diagnosis.CD, DiseaseState.REMISSION, frozenset({"lactose_intolerant"})),
    "cd_remission_ibs": Profile(Diagnosis.CD, DiseaseState.REMISSION, frozenset({"ibs_like_symptoms"})),
    "uc_remission": Profile(Diagnosis.UC, DiseaseState.REMISSION),
    "uc_flare": Profile(Diagnosis.UC, DiseaseState.FLARE),
}


def _path(steps) -> list:
    return [(s.component, s.level, s.rule.id, sorted((src.key, src.quote) for src in s.rule.sources)) for s in steps]


def parity(neo, mem: MemoryGraph, max_mismatches: int = 20) -> dict:
    """Compare every answer; returns counts, the first mismatches and query times (ms) for ``neo``."""
    times: dict[str, list[float]] = {"search_dish": [], "get_components": [], "explain_verdict_path": []}
    checked = {"names": 0, "dishes": 0, "verdict_paths": 0}
    mismatches: list[dict] = []

    def timed(kind, fn, *a):
        t0 = time.perf_counter()
        out = fn(*a)
        times[kind].append((time.perf_counter() - t0) * 1000)
        return out

    for dish in sorted(mem.dishes.values(), key=lambda d: d.id):
        for name in dict.fromkeys(n for n in (dish.name_en, dish.name_bn, *dish.aliases) if n):
            checked["names"] += 1
            a = [m.dish_id for m in timed("search_dish", neo.search_dish, name)][:1]
            b = [m.dish_id for m in mem.search_dish(name)][:1]
            if a != b:
                mismatches.append({"check": "search_dish", "query": name, "neo4j": a, "seeds": b})
        checked["dishes"] += 1
        a, b = timed("get_components", neo.get_components, dish.id), mem.get_components(dish.id)
        if a["components"] != b["components"]:
            mismatches.append({"check": "get_components.components", "dish": dish.id})
        for key in ("ingredients", "gentler_alternatives"):  # Neo4j returns these sorted; order carries no meaning
            if sorted(a[key]) != sorted(b[key]):
                mismatches.append({"check": f"get_components.{key}", "dish": dish.id})
        for pname, profile in PROFILES.items():
            checked["verdict_paths"] += 1
            if _path(timed("explain_verdict_path", neo.explain_verdict_path, dish.id, profile)) != \
                    _path(mem.explain_verdict_path(dish.id, profile)):
                mismatches.append({"check": "explain_verdict_path", "dish": dish.id, "profile": pname})
    return {
        "checked": checked,
        "mismatch_count": len(mismatches),
        "by_check": {k: sum(m["check"].split(".")[0] == k for m in mismatches)
                     for k in ("search_dish", "get_components", "explain_verdict_path")},
        "mismatches": mismatches[:max_mismatches],
        "median_ms": {k: round(statistics.median(v), 1) if v else None for k, v in times.items()},
    }


def markdown(report: dict) -> str:
    c, ms, by = report["checked"], report["median_ms"], report["by_check"]
    result = ("Neo4j gives the same answers as the seeds." if report["ok"]
              else "Neo4j differs from the seeds; see neo4j.json.")
    lines = [
        "# Neo4j parity check",
        "",
        (f"*Run {report['run_at']} on commit `{report['git_commit']}` against `{report['host']}` with "
         "`uv run --extra neo4j python -m happygut_mcp.neo4j_check`. Approved seeds only; no patient data.*"),
        "",
        ("The foodgraph MCP server can read the knowledge graph from Neo4j (`HAPPYGUT_GRAPH_BACKEND=neo4j`) or "
         "build it in memory from the reviewed seeds. This check asks both the same questions."),
        "",
        "| Check | Compared | Mismatches | Median Neo4j query |",
        "|---|---|---|---|",
        (f"| `search_dish`: top dish for every stored name | {c['names']} names | "
         f"{by['search_dish']} | {ms['search_dish']} ms |"),
        (f"| `get_components`: levels, ingredients, alternatives | {c['dishes']} dishes | "
         f"{by['get_components']} | {ms['get_components']} ms |"),
        (f"| `explain_verdict_path`: rules, order, sources, quotes | {c['verdict_paths']} dish × profile pairs | "
         f"{by['explain_verdict_path']} | {ms['explain_verdict_path']} ms |"),
        "",
        f"**Result: {result}**",
        "",
        ("Query times include the network round trip to the database. The live app keeps its in-memory copy of "
         "the same graph for speed; Neo4j serves AI clients through the MCP server."),
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    load_env()
    if not os.environ.get("NEO4J_URI") or not os.environ.get("NEO4J_PASSWORD"):
        print("Set NEO4J_URI and NEO4J_PASSWORD (environment or the repo-root .env).", file=sys.stderr)
        return 2
    from .neo4j_graph import Neo4jGraph

    neo = Neo4jGraph.from_env(include_drafts=False)
    neo.database = os.environ.get("NEO4J_DATABASE") or None
    try:
        result = parity(neo, MemoryGraph.from_seeds(include_drafts=False))
    finally:
        neo.driver.close()
    report = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "host": safe_host(os.environ["NEO4J_URI"]),
        **result,
        "ok": result["mismatch_count"] == 0,
    }
    evals = ROOT / "evals"
    (evals / "neo4j.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (evals / "NEO4J.md").write_text(markdown(report), encoding="utf-8")
    c = result["checked"]
    print(f"{c['names']} names, {c['dishes']} dishes, {c['verdict_paths']} verdict paths compared; "
          f"{result['mismatch_count']} mismatches. Report: evals/NEO4J.md")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
