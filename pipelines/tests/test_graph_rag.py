"""Graph-guided retrieval: the graph links Rule Cards to their quoted passages, links entities, and keeps paths."""

from __future__ import annotations

import pytest
from happygut_pipelines.graph_rag import Entities, KnowledgeGraph
from happygut_pipelines.passages import Passages


@pytest.fixture(scope="module")
def graph() -> KnowledgeGraph:
    return KnowledgeGraph(Passages())


def test_every_corpus_quote_has_an_anchor_passage(graph: KnowledgeGraph) -> None:
    for r in graph.rules:
        for s in r.get("sources", []):
            in_corpus = graph.by_pmid.get(str(s.get("pmid", ""))) or graph.by_doi.get(str(s.get("doi", "")).lower())
            if in_corpus and len(s.get("quote") or "") >= 40:
                assert r["id"] in graph.anchors, f"{r['id']}: quoted sentence not found in {in_corpus}"


def test_linking_uses_dish_names_and_app_labels(graph: KnowledgeGraph) -> None:
    e = graph.link("Should people with a Crohn's stricture avoid nuts and seeds?")
    assert e.components == ("skins_seeds_nuts",) and e.diagnosis == "CD" and e.stricturing
    assert "capsaicin_spice" in graph.link("ঝাল খাবার কি আইবিডির উপসর্গ বাড়ায়?").components  # Bangla app label
    kacchi = graph.link("I had kacchi biryani")
    assert "dish.kacchi_biryani" in kacchi.dishes and "fat" in kacchi.components
    assert graph.link("Which foods do IBD patients most often avoid?") == Entities()


def test_walk_ranks_quoted_passage_first_and_keeps_its_path(graph: KnowledgeGraph) -> None:
    rule = next(r for r in graph.rules if r["id"] in graph.anchors)
    e = Entities((rule["component"],), (), rule["applies_to"]["diagnosis"][0], rule["applies_to"]["state"][0])
    walked = graph.walk(e)
    top = max(walked.values(), key=lambda g: g.score)
    assert top.score == 3 and any(rule["id"] in p and "quoted sentence" in p for p in top.paths)


def test_search_fuses_and_falls_back(graph: KnowledgeGraph) -> None:
    q = "insoluble fibre in Crohn's disease stricture during remission: symptoms and dietary advice"
    guided = graph.search(q, k=5, entities=Entities(("insoluble_fibre",), (), "CD", "remission", True), method="keyword")
    assert len(guided) == 5 and any(g.paths for g in guided)
    plain = graph.search("Which foods do IBD patients most often avoid?", k=5, method="keyword")
    base = graph.p.search("Which foods do IBD patients most often avoid?", k=5, method="keyword")
    assert [g.hit.id for g in plain] == [h.id for h in base] and not any(g.paths for g in plain)


def test_graph_evidence_returns_a_cited_quote(graph: KnowledgeGraph) -> None:
    quote = graph.evidence("fat", "CD", "flare", method="keyword")
    assert quote is not None and quote.pmcid in graph.p.papers and "fat" in quote.sentence.lower()
