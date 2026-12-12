"""Paper corpus (R2): licence check, cleaning, chunking, and passage search."""

import json
import xml.etree.ElementTree as ET

from happygut_pipelines.corpus import CORPUS, chunk_section, licence_of, paper_meta, sections, split_sentences
from happygut_pipelines.passages import BM25, COMPONENT_TERMS, Passages, app_queries, query_for, rrf, tokens

ARTICLE = """<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><journal-meta><journal-title-group><journal-title>Nutrients</journal-title></journal-title-group></journal-meta>
<article-meta><article-id pub-id-type="pmid">1</article-id><article-id pub-id-type="doi">10.1/x</article-id>
<title-group><article-title>Diet and IBD</article-title></title-group>
<contrib-group content-type="author"><contrib><name><surname>Rahman</surname><given-names>Nusrat J</given-names></name></contrib>
<contrib><name><surname>Khan</surname><given-names>A</given-names></name></contrib></contrib-group>
<pub-date><year>2024</year></pub-date>
<permissions><license><license-p>Open access under <ext-link xlink:href="{url}">this licence</ext-link>.</license-p></license></permissions>
<abstract><p>Onion and garlic are rich in fructans, a FODMAP that many people with IBD report.</p></abstract></article-meta></front>
<body><sec><title>Results</title><p>Fructans were linked to bloating in quiescent IBD [<xref ref-type="bibr" rid="b1">1</xref>,<xref ref-type="bibr" rid="b2">2</xref>] in two trials (<xref ref-type="fig" rid="f1">Figure 1</xref>; pooled OR 1.5).</p>
<table-wrap><table><tr><td>secret table text</td></tr></table></table-wrap></sec>
<sec><title>Funding</title><p>This work was funded by a grant from somewhere with enough words here.</p></sec></body></article>"""


def _root(url: str = "http://creativecommons.org/licenses/by/4.0/") -> ET.Element:
    return ET.fromstring(ARTICLE.replace("{url}", url))


def test_only_cc_by_and_cc0_licences_are_accepted():
    assert licence_of(_root())[0] == "CC BY 4.0"
    assert licence_of(_root("https://creativecommons.org/publicdomain/zero/1.0/"))[0] == "CC0 1.0"
    for url in ("http://creativecommons.org/licenses/by-nc/4.0/", "http://creativecommons.org/licenses/by-nd/4.0/",
                "http://creativecommons.org/licenses/by-nc-sa/3.0/", "https://example.org/publisher-licence"):
        assert licence_of(_root(url))[0] == "", url


def test_reference_markers_tables_and_admin_sections_are_dropped():
    secs = dict(sections(_root()))
    assert "Funding" not in " ".join(secs)
    text = secs["Results"][0]
    assert "[" not in text and "secret" not in text and "(;" not in text
    assert text.startswith("Fructans were linked to bloating in quiescent IBD in two trials (pooled OR 1.5)")
    meta = paper_meta(_root(), "PMC1")
    assert meta.citation() == "Rahman NJ et al. Diet and IBD. Nutrients. 2024."


def test_chunks_stay_within_bounds_and_sentences_split_sensibly():
    paras = [" ".join(["word"] * 90) + "." for _ in range(8)]
    chunks = chunk_section(paras)
    assert all(len(c.split()) <= 320 for c in chunks) and sum(len(c.split()) for c in chunks) == 8 * 90
    assert split_sentences("Smith et al. found it. Then (B) followed. Done.") == ["Smith et al. found it.", "Then (B) followed.", "Done."]


def test_shipped_corpus_is_consistent_and_licensed():
    papers = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))["papers"]
    chunks = [json.loads(line) for line in (CORPUS / "chunks.jsonl").read_text(encoding="utf-8").splitlines() if line]
    assert len(papers) >= 25
    assert all(p["licence"].startswith(("CC BY", "CC0")) for p in papers)
    ids = [c["id"] for c in chunks]
    assert len(ids) == len(set(ids))
    assert {c["pmcid"] for c in chunks} == {p["pmcid"] for p in papers}
    assert {p["rule_card"] for p in papers if p["rule_card"]} >= {"LIMDI2018", "MORTON2020", "HASKEY2017", "SOOD2019"}


def test_bm25_and_rrf():
    bm = BM25([tokens("onion garlic fructans bloating"), tokens("coffee and caffeine"), tokens("fructans in wheat")])
    s = bm.scores(tokens("fructans onion"))
    assert s[0] > s[2] > s[1] == 0
    assert rrf([[1, 2, 3], [3, 1]])[0] == 1
    assert tokens("Fibers and fibre") == ["fibre", "fibre"]


def test_queries_come_from_engine_facts_only():
    q = app_queries()
    assert len(q) == len(COMPONENT_TERMS) * 4 + 4  # component x diagnosis x state, plus CD stricturing for 2 fibre rules x 2 states
    assert query_for("fructans", "CD", "remission").startswith("fructans FODMAP onion garlic wheat in Crohn's disease")


def test_evidence_quotes_a_sentence_that_names_the_component():
    p = Passages()
    seen: set[str] = set()
    for comp in ("fructans", "fat", "lactose", "capsaicin_spice", "red_processed_meat"):
        quote = p.evidence(comp, "CD", "flare")
        assert quote is not None, comp
        assert quote.sentence in " ".join(c["text"] for c in p.chunks if c["id"] == quote.id)
        assert set(tokens(quote.sentence)) & set(tokens(COMPONENT_TERMS[comp][0]))
        assert not any(w in quote.sentence.lower() for w in ("mice", "mesalazine", "steroid", "medication"))
        seen.add(quote.pmcid)
    first = p.evidence("fructans", "CD", "flare")
    assert p.evidence("fructans", "CD", "flare", exclude={first.pmcid}).pmcid != first.pmcid


def test_vectors_for_other_passages_are_ignored(tmp_path):
    for name in ("chunks.jsonl", "manifest.json"):
        (tmp_path / name).write_text((CORPUS / name).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "vectors.json").write_text(json.dumps({"dims": 2, "variants": ["plain"], "ids": ["paper:X#1"]}), encoding="utf-8")
    (tmp_path / "vectors.plain.f16").write_bytes(b"\x00" * 4)
    p = Passages(tmp_path)
    assert p.vectors == {} and p.search("fructans onion", method="embedding") == []
    assert p.search("fructans onion", method="hybrid")  # falls back to keyword ranking


def test_quotes_are_never_about_the_other_disease_only():
    import re

    p = Passages()
    for q in app_queries().values():
        quote = p.evidence(q["component"], q["diagnosis"], q["state"], q["stricturing"])
        if quote is None:
            continue
        other = r"\b(UC|ulcerative colitis)\b" if q["diagnosis"] == "CD" else r"\b(CD|Crohn)"
        own = r"\b(CD|Crohn)" if q["diagnosis"] == "CD" else r"\b(UC|ulcerative colitis)\b"
        assert not (re.search(other, quote.sentence) and not re.search(own, quote.sentence)), (q, quote.sentence)
