from dataclasses import replace

from test_neo4j_graph import MEM, G

from happygut_mcp.neo4j_check import PROFILES, markdown, parity


def test_fake_neo4j_matches_the_seeds_everywhere():
    r = parity(G, MEM)
    assert r["mismatch_count"] == 0, r["mismatches"]
    assert r["checked"]["dishes"] == len(MEM.dishes)
    assert r["checked"]["verdict_paths"] == len(MEM.dishes) * len(PROFILES)
    assert r["checked"]["names"] >= 2 * len(MEM.dishes)


class WrongQuote:
    """Neo4j that returns another rule's sentence, as the old shared-Source model could."""

    def __init__(self, inner):
        self.inner = inner

    def search_dish(self, q):
        return self.inner.search_dish(q)

    def get_components(self, d):
        return self.inner.get_components(d)

    def explain_verdict_path(self, dish, profile):
        steps = self.inner.explain_verdict_path(dish, profile)
        if steps and steps[0].rule.sources:
            src = replace(steps[0].rule.sources[0], quote="a different rule's sentence")
            steps[0] = replace(steps[0], rule=replace(steps[0].rule, sources=(src, *steps[0].rule.sources[1:])))
        return steps


def test_a_wrong_quote_is_caught():
    r = parity(WrongQuote(MEM), MEM)
    assert r["mismatch_count"] > 0 and all(m["check"] == "explain_verdict_path" for m in r["mismatches"])


def test_report_states_the_result():
    r = {**parity(G, MEM), "run_at": "2026-12-14T00:00:00+00:00", "git_commit": "abc", "host": "neo4j+s://<instance>.databases.neo4j.io", "ok": True}
    md = markdown(r)
    assert "same answers as the seeds" in md and "<instance>" in md
