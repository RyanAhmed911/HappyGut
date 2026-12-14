from happygut_pipelines import neo4j_sync as ns
from happygut_pipelines.graph import CONSTRAINTS, MemoryGraph, graph_statements

G = MemoryGraph.from_seeds(include_drafts=False)


class Result:
    def __init__(self, n=0):
        self.n = n

    def consume(self):
        return None

    def single(self):
        return {"n": self.n}


class Recorder:
    """Records what the sync sends, in order, and which transaction each statement went to."""

    def __init__(self):
        self.calls = []

    def session(self, **kw):
        rec = self

        class Tx:
            def run(self, q, **p):
                rec.calls.append(("tx", q, p))
                return Result()

        class Session:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def run(self, q, **p):
                rec.calls.append(("auto", q, p))
                return Result()

            def execute_write(self, fn):
                rec.calls.append(("begin", "", {}))
                return fn(Tx())

        return Session()


def test_schema_runs_alone_and_data_in_one_write_transaction():
    rec = Recorder()
    ns.sync(rec, G)
    kinds = [k for k, _, _ in rec.calls]
    assert kinds[: len(CONSTRAINTS)] == ["auto"] * len(CONSTRAINTS)
    assert [q for _, q, _ in rec.calls[: len(CONSTRAINTS)]] == CONSTRAINTS
    assert kinds[len(CONSTRAINTS)] == "begin" and kinds.count("begin") == 1
    data = [q for k, q, _ in rec.calls if k == "tx"]
    assert len(data) == len(graph_statements(G)) - len(CONSTRAINTS)
    assert "DETACH DELETE" in data[-1], "stale dishes and rules are removed last, after the upserts"


def test_expected_counts_follow_the_seeds():
    e = ns.expected_counts(G)
    assert e["dishes"] == len(G.dishes) and e["rule_cards"] == len(G.rules) == e["about"]
    non_none = sum(1 for d in G.dishes.values() for v in G.get_components(d.id)["components"].values() if v != "none")
    assert e["has_component"] == non_none
    assert e["sources"] <= e["cites"]


def test_each_rule_keeps_its_own_quote_on_the_citation():
    upsert = next(s for s, _ in graph_statements(G) if "MERGE (r:RuleCard" in s)
    assert "MERGE (r)-[:CITES {quote: src.quote}]->(s)" in upsert and "SET s += src" not in upsert
    rows = next(p["rows"] for s, p in graph_statements(G) if "MERGE (r:RuleCard" in s)
    quotes = {}
    for r in rows:
        for s in r["sources"]:
            quotes.setdefault(s["key"], set()).add(s["quote"])
    assert any(len(q) > 1 for q in quotes.values()), "some papers back several rules with different sentences"


def test_a_rule_quoting_one_paper_twice_keeps_both_sentences():
    # RC-LACTOSE-M quotes GODALA2022 twice; one CITES link per sentence, so both survive in Neo4j.
    rows = next(p["rows"] for s, p in graph_statements(G) if "MERGE (r:RuleCard" in s)
    twice = [r for r in rows if len({s["key"] for s in r["sources"]}) < len(r["sources"])]
    assert twice, "the seeds have a rule that quotes one paper twice"
    assert ns.expected_counts(G)["cites"] == sum(len(r["sources"]) for r in rows)


def test_compare_reports_only_differences():
    assert ns.compare({"dishes": 109, "about": 25}, {"dishes": 109, "about": 24}) == {"about": {"expected": 25, "found": 24}}


def test_host_hides_instance_id():
    assert ns.safe_host("neo4j+s://ab12cd34.databases.neo4j.io") == "neo4j+s://<instance>.databases.neo4j.io"
    assert ns.safe_host("bolt://localhost:7687") == "bolt://localhost"


def test_env_file_fills_only_missing_neo4j_keys(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('NEO4J_URI="bolt://localhost:7687"\nNEO4J_DATABASE=from_file\nOTHER=1\n# NEO4J_USERNAME=no\n')
    monkeypatch.delenv("NEO4J_URI", raising=False)
    monkeypatch.setenv("NEO4J_DATABASE", "from_env")
    monkeypatch.delenv("OTHER", raising=False)
    ns.load_env(env)
    import os
    assert os.environ["NEO4J_URI"] == "bolt://localhost:7687"
    assert os.environ["NEO4J_DATABASE"] == "from_env", "the environment wins over the file"
    assert "OTHER" not in os.environ, "only NEO4J_* keys are read"


def test_dry_run_needs_no_connection(capsys):
    assert ns.main(["--dry-run"]) == 0
    assert "dishes" in capsys.readouterr().out


def test_aura_uri_uses_certifi_roots_and_stays_encrypted():
    import pytest
    pytest.importorskip("neo4j")
    pytest.importorskip("certifi")
    uri, extra = ns.driver_config("neo4j+s://ab12cd34.databases.neo4j.io")
    assert uri == "neo4j://ab12cd34.databases.neo4j.io"
    assert extra["encrypted"] is True and extra["trusted_certificates"] is not None


def test_other_schemes_are_left_alone():
    for uri in ("bolt://localhost:7687", "neo4j+ssc://x.databases.neo4j.io", "neo4j://localhost"):
        assert ns.driver_config(uri) == (uri, {})
