"""Load the reviewed food knowledge graph into Neo4j (AuraDB Free) and check that it arrived.

    cd pipelines
    uv run --extra neo4j python -m happygut_pipelines.neo4j_sync             # sync, then count check
    uv run --extra neo4j python -m happygut_pipelines.neo4j_sync --check     # count check only, no writes
    uv run python -m happygut_pipelines.neo4j_sync --dry-run                 # what would be written; no connection

Connection: ``NEO4J_URI``, ``NEO4J_USERNAME`` (default ``neo4j``), ``NEO4J_PASSWORD`` and optional
``NEO4J_DATABASE``, from the environment or, when missing there, from the repo-root ``.env`` file.

Only approved seeds are loaded: dishes, ingredients, components, Rule Cards and their cited sources. No
patient data. The Cypher comes from :func:`happygut_pipelines.graph.graph_statements`, is parameterised
and idempotent, so a second run changes nothing; dishes and Rule Cards no longer in the seeds are removed.

Writes ``evals/neo4j_sync.json``: what was expected, what Neo4j holds, the time, the git commit and the
host with the instance ID hidden. Never the password.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from .graph import CONSTRAINTS, MemoryGraph, graph_statements

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "evals" / "neo4j_sync.json"

# What Neo4j should hold after a sync. Ingredient and Source nodes are counted only when something links
# to them, because a sync never deletes a shared node that an old dish or rule used to point at.
COUNT_QUERIES = {
    "dishes": "MATCH (n:Dish) RETURN count(n) AS n",
    "rule_cards": "MATCH (n:RuleCard) RETURN count(n) AS n",
    "components": "MATCH (n:Component) RETURN count(n) AS n",
    "ingredients": "MATCH (:Dish)-[:CONTAINS]->(n:Ingredient) RETURN count(DISTINCT n) AS n",
    "sources": "MATCH (:RuleCard)-[:CITES]->(n:Source) RETURN count(DISTINCT n) AS n",
    "has_component": "MATCH (:Dish)-[r:HAS_COMPONENT]->(:Component) RETURN count(r) AS n",
    "contains": "MATCH (:Dish)-[r:CONTAINS]->(:Ingredient) RETURN count(r) AS n",
    "gentler_alternative": "MATCH (:Dish)-[r:GENTLER_ALTERNATIVE]->(:Dish) RETURN count(r) AS n",
    "about": "MATCH (:RuleCard)-[r:ABOUT]->(:Component) RETURN count(r) AS n",
    "cites": "MATCH (:RuleCard)-[r:CITES]->(:Source) RETURN count(r) AS n",
}


def expected_counts(graph: MemoryGraph) -> dict[str, int]:
    """The counts the statements produce, computed from the same rows they send."""
    statements = graph_statements(graph)
    dish_rows = next(p["rows"] for s, p in statements if "MERGE (d:Dish" in s)
    rule_rows = next(p["rows"] for s, p in statements if "MERGE (r:RuleCard" in s)
    component_rows = next(p["rows"] for s, p in statements if "MERGE (c:Component {id: row.id})" in s)
    dish_ids = {d["id"] for d in dish_rows}
    ingredients = {i["id"] for d in dish_rows for i in d["ingredients"]}
    sources = {s["key"] for r in rule_rows for s in r["sources"]}
    components = {c["id"] for c in component_rows} | {r["component"] for r in rule_rows}
    return {
        "dishes": len(dish_rows),
        "rule_cards": len(rule_rows),
        "components": len(components),
        "ingredients": len(ingredients),
        "sources": len(sources),
        "has_component": sum(len({c["id"] for c in d["components"]}) for d in dish_rows),
        "contains": sum(len({i["id"] for i in d["ingredients"]}) for d in dish_rows),
        "gentler_alternative": sum(len({a for a in d["alternatives"] if a in dish_ids}) for d in dish_rows),
        "about": len(rule_rows),
        "cites": sum(len({(s["key"], s["quote"]) for s in r["sources"]}) for r in rule_rows),
    }


def sync(driver, graph: MemoryGraph, database: str | None = None) -> float:
    """Write the graph. Schema statements run on their own (Neo4j won't mix them with writes in one
    transaction); the data statements run in a single write transaction, so a failure leaves the old graph."""
    started = time.perf_counter()
    statements = graph_statements(graph)
    schema = [(s, p) for s, p in statements if s in CONSTRAINTS]
    data = [(s, p) for s, p in statements if s not in CONSTRAINTS]
    with driver.session(database=database) as session:
        for statement, params in schema:
            session.run(statement, **params).consume()

        def write(tx):
            for statement, params in data:
                tx.run(statement, **params).consume()

        session.execute_write(write)
    return time.perf_counter() - started


def count(driver, database: str | None = None) -> dict[str, int]:
    with driver.session(database=database, default_access_mode="READ") as session:
        return {name: session.execute_read(lambda tx, q=q: tx.run(q).single()["n"])
                for name, q in COUNT_QUERIES.items()}


def compare(expected: dict[str, int], found: dict[str, int]) -> dict[str, dict[str, int]]:
    return {k: {"expected": v, "found": found.get(k, -1)} for k, v in expected.items() if found.get(k) != v}


def driver_config(uri: str) -> tuple[str, dict]:
    """Check Aura's certificate against Mozilla's root list (certifi) rather than the OS store.

    On Windows, Python only trusts roots already in the machine's store, and Windows adds missing roots
    only when another program asks for them, so a valid Aura certificate can fail with "self-signed
    certificate in certificate chain". The driver accepts custom roots only on the plain schemes, so
    ``neo4j+s://`` becomes ``neo4j://`` with encryption on: still encrypted, still fully verified.
    Other schemes (``neo4j+ssc``, ``bolt``, local) are left alone.
    """
    scheme, sep, rest = uri.partition("://")
    if sep and scheme in ("neo4j+s", "bolt+s"):
        try:
            import certifi
            from neo4j import TrustCustomCAs
        except ImportError:
            return uri, {}
        return f"{scheme[:-2]}://{rest}", {"encrypted": True, "trusted_certificates": TrustCustomCAs(certifi.where())}
    return uri, {}


def load_env(path: Path = ROOT / ".env") -> None:
    """Fill missing NEO4J_* variables from a .env file (KEY=VALUE lines); the environment wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        if key.startswith("NEO4J_") and key not in os.environ:
            os.environ[key] = value.strip().strip('"').strip("'")


def safe_host(uri: str) -> str:
    """Scheme and host with the instance ID hidden: neo4j+s://<instance>.databases.neo4j.io."""
    parsed = urlparse(uri)
    host = parsed.hostname or ""
    parts = host.split(".")
    if len(parts) > 2:
        host = ".".join(["<instance>", *parts[1:]])
    return f"{parsed.scheme}://{host}"


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only count what Neo4j holds; write nothing")
    parser.add_argument("--dry-run", action="store_true", help="show what would be written; don't connect")
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args(argv)

    graph = MemoryGraph.from_seeds(include_drafts=False)
    expected = expected_counts(graph)
    if args.dry_run:
        print(f"{len(graph_statements(graph))} statements; Neo4j would hold:")
        for k, v in expected.items():
            print(f"  {k:<20} {v}")
        return 0

    load_env()
    uri, password = os.environ.get("NEO4J_URI", ""), os.environ.get("NEO4J_PASSWORD", "")
    if not uri or not password:
        print("Set NEO4J_URI and NEO4J_PASSWORD (environment or the repo-root .env).", file=sys.stderr)
        return 2
    try:
        from neo4j import GraphDatabase
    except ImportError:
        print("The Neo4j driver isn't installed: run with `uv run --extra neo4j ...`.", file=sys.stderr)
        return 2

    database = os.environ.get("NEO4J_DATABASE") or None
    target, extra = driver_config(uri)
    with GraphDatabase.driver(target, auth=(os.environ.get("NEO4J_USERNAME", "neo4j"), password), **extra) as driver:
        driver.verify_connectivity()
        seconds = None if args.check else sync(driver, graph, database)
        found = count(driver, database)

    mismatches = compare(expected, found)
    report = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "host": safe_host(uri),
        "mode": "check" if args.check else "sync",
        "sync_seconds": round(seconds, 2) if seconds is not None else None,
        "expected": expected,
        "found": found,
        "ok": not mismatches,
        "mismatches": mismatches,
        "note": "Approved seeds only: dishes, ingredients, components, Rule Cards and cited sources. No patient data.",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in expected.items():
        mark = "ok" if found.get(k) == v else "MISMATCH"
        print(f"  {k:<20} expected {v:<5} found {found.get(k)!s:<5} {mark}")
    print(("Neo4j matches the seeds." if not mismatches else "Neo4j does NOT match the seeds.")
          + f" Report: {args.report.relative_to(ROOT) if args.report.is_relative_to(ROOT) else args.report}")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
