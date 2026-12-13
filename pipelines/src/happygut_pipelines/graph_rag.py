"""Graph-guided retrieval: walk the food knowledge graph to the papers behind the rules, then search there first.

The graph is built in memory from the reviewed seeds and the paper corpus (no graph database is needed at this size):

    Dish -CONTAINS(level)-> Component <-ABOUT- Rule Card -CITES(quote)-> Paper -HAS-> Passage -MENTIONS-> Component

1. **Link entities** in the question: dish names (English, Bangla, other spellings from ``data/seeds/dishes``) give
   their medium or high components; component words come from ``passages.COMPONENT_TERMS`` and the app's own
   Bangla and English component labels (``apps/web/src/locales``); diagnosis and disease state from fixed words.
   The meal check passes the situation directly (component, diagnosis, state), so it needs no linking.
2. **Walk** from each component to the Rule Cards about it that apply to that diagnosis and state, to the papers they
   cite, to those papers' passages. Score per passage: 3 if it holds the exact sentence a Rule Card quotes (the
   verified anchor), 2 if it is in a cited paper and names the component, 1 if any paper's passage names both the
   component and the person's diagnosis.
3. **Fuse** the graph ranking with the ordinary search (reciprocal rank fusion), so the graph steers the results
   without replacing them; a question with no linked entity falls back to ordinary search unchanged.

Every hit keeps the path that brought it (for example ``Chilli heat → RC-SPICE-FLARE → PMC7650696``), so an answer can
say why a passage was chosen. Measured against ordinary search in ``evals/GRAPH_RAG.md``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .passages import _CD, _UC, COMPONENT_TERMS, Hit, Passages, rrf, tokens
from .seeds import DEFAULT_SEEDS

LOCALES = DEFAULT_SEEDS.parents[1] / "apps" / "web" / "src" / "locales"
LINKED_LEVELS = {"medium", "high"}
# Words in labels that say nothing about the component ("very spicy food" -> "spicy").
_GENERIC = {"food", "foods", "high", "very", "excess", "and", "or", "red", "খাবার", "খাবারের", "বেশি", "খুব", "বা", "ও",
            "অতিরিক্ত", "লাল"}
_DIAGNOSIS = {"CD": re.compile(r"crohn|ক্রোন", re.IGNORECASE), "UC": re.compile(r"colitis|কোলাইটিস", re.IGNORECASE)}
_STATE = {"flare": re.compile(r"\bflare|relapse|active disease|ফ্লেয়ার|ফ্লেয়ার", re.IGNORECASE),
          "remission": re.compile(r"remission|রেমিশন", re.IGNORECASE)}
_STRICTURE = re.compile(r"strictur|narrow|সরু", re.IGNORECASE)
_BN_WORD = re.compile(r"[ঀ-৿]+")


@dataclass(frozen=True)
class Entities:
    components: tuple[str, ...] = ()
    dishes: tuple[str, ...] = ()
    diagnosis: str | None = None
    state: str | None = None
    stricturing: bool = False


@dataclass
class GraphHit:
    hit: Hit
    score: int = 0
    paths: list[str] = field(default_factory=list)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


class KnowledgeGraph:
    def __init__(self, passages: Passages, seeds: Path = DEFAULT_SEEDS, locales: Path = LOCALES):
        self.p = passages
        self.by_pmid = {str(x["pmid"]): pmcid for pmcid, x in passages.papers.items() if x.get("pmid")}
        self.by_doi = {str(x["doi"]).lower(): pmcid for pmcid, x in passages.papers.items() if x.get("doi")}
        self.rules = [yaml.safe_load(f.read_text(encoding="utf-8")) for f in sorted((seeds / "rule_cards").glob("*.yaml"))]
        self.rules = [r for r in self.rules if r.get("status") == "approved"]
        self.dishes = [yaml.safe_load(f.read_text(encoding="utf-8")) for f in sorted((seeds / "dishes").glob("*.yaml"))]
        self.dishes = [d for d in self.dishes if d.get("status") == "approved"]
        self.labels = self._labels(locales)
        self._norm_text = [_norm(c["text"]) for c in passages.chunks]
        self._index = {pid: n for n, pid in enumerate(passages.ids)}
        self._mentions = [self._components_in(set(tokens(c["text"]))) for c in passages.chunks]
        self._dx = [{d for d, rx in (("CD", _CD), ("UC", _UC)) if rx.search(c["text"])} for c in passages.chunks]
        self.edges: list[tuple[str, str, str]] = []
        self.anchors: dict[str, dict[int, str]] = {}  # rule id -> passage index -> paper
        self.cited: dict[str, set[str]] = {}  # rule id -> papers in the corpus
        for r in self.rules:
            self.edges.append((r["id"], "ABOUT", r["component"]))
            for s in r.get("sources", []):
                pmcid = self.by_pmid.get(str(s.get("pmid", ""))) or self.by_doi.get(str(s.get("doi", "")).lower())
                if not pmcid:
                    continue
                self.cited.setdefault(r["id"], set()).add(pmcid)
                self.edges.append((r["id"], "CITES", pmcid))
                quote = _norm(s.get("quote") or "")
                if len(quote) >= 40:
                    for i, c in enumerate(passages.chunks):
                        if c["pmcid"] == pmcid and quote[:60] in self._norm_text[i]:
                            self.anchors.setdefault(r["id"], {})[i] = pmcid
        for d in self.dishes:
            for comp, level in (d.get("components") or {}).items():
                if level in LINKED_LEVELS:
                    self.edges.append((d["id"], "CONTAINS", comp))

    # ---- entity linking
    @staticmethod
    def _labels(locales: Path) -> dict[str, set[str]]:
        words: dict[str, set[str]] = {c: set(tokens(COMPONENT_TERMS[c][0])) for c in COMPONENT_TERMS}
        for lang in ("en", "bn"):
            path = locales / f"{lang}.json"
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            for comp in COMPONENT_TERMS:
                for text in (data.get("component", {}).get(comp, ""), data.get("factor", {}).get(f"food_{comp}", "")):
                    found = _BN_WORD.findall(text) if lang == "bn" else tokens(text)
                    words[comp] |= {w for w in found if w.lower() not in _GENERIC and len(w) > 1}
        return words

    def _components_in(self, toks: set[str]) -> set[str]:
        return {c for c, (must, _) in COMPONENT_TERMS.items() if toks & set(tokens(must))}

    def link(self, text: str) -> Entities:
        toks = set(tokens(text))
        bn = _BN_WORD.findall(text)
        comps = {c for c, words in self.labels.items()
                 if toks & words or any(w.startswith(lw) for w in bn for lw in words if _BN_WORD.fullmatch(lw))}
        low = f" {_norm(text)} "
        dishes = []
        for d in self.dishes:
            names = [d["name_en"], *(d.get("aliases") or [])]
            if any(f" {_norm(n)} " in low for n in names if len(_norm(n)) > 2) or (d["name_bn"] and d["name_bn"] in text):
                dishes.append(d["id"])
                comps |= {c for c, lv in (d.get("components") or {}).items() if lv in LINKED_LEVELS}
        dx = [d for d, rx in _DIAGNOSIS.items() if rx.search(text)]
        st = [s for s, rx in _STATE.items() if rx.search(text)]
        return Entities(tuple(sorted(comps)), tuple(dishes), dx[0] if len(dx) == 1 else None,
                        st[0] if len(st) == 1 else None, bool(_STRICTURE.search(text)))

    # ---- walk
    def walk(self, e: Entities) -> dict[int, GraphHit]:
        found: dict[int, GraphHit] = {}

        def add(i: int, score: int, path: str) -> None:
            g = found.setdefault(i, GraphHit(self._hit(i)))
            g.score = max(g.score, score)
            if path not in g.paths:
                g.paths.append(path)

        for comp in e.components:
            for r in self.rules:
                a = r["applies_to"]
                if r["component"] != comp or (e.diagnosis and e.diagnosis not in a["diagnosis"]) or \
                        (e.state and e.state not in a["state"]):
                    continue
                for i, pmcid in self.anchors.get(r["id"], {}).items():
                    add(i, 3, f"{comp} → {r['id']} → {pmcid} (quoted sentence)")
                for pmcid in self.cited.get(r["id"], ()):
                    for i, c in enumerate(self.p.chunks):
                        if c["pmcid"] == pmcid and comp in self._mentions[i]:
                            add(i, 2, f"{comp} → {r['id']} → {pmcid}")
            for i in range(len(self.p.chunks)):
                if comp in self._mentions[i] and (e.diagnosis in self._dx[i] if e.diagnosis else self._dx[i]):
                    add(i, 1, f"{comp} → {self.p.chunks[i]['pmcid']}")
        return found

    def _hit(self, i: int, rank: int = 0) -> Hit:
        c = self.p.chunks[i]
        return Hit(self.p.ids[i], c["pmcid"], c["section"], c["text"], rank)

    # ---- search
    def search(self, query: str, k: int = 10, entities: Entities | None = None, method: str = "hybrid",
               headers: bool | None = None, embed=None) -> list[GraphHit]:
        """Graph-guided search. ``entities``: the situation when the caller knows it (the meal check);
        otherwise they are linked from ``query``."""
        e = entities if entities is not None else self.link(query)
        base = self.p.search(query, k=50, method=method, headers=headers, embed=embed)
        base_idx = [self._index[h.id] for h in base]
        walked = self.walk(e) if e.components else {}
        if not walked:
            return [GraphHit(h) for h in base[:k]]
        base_rank = {i: r for r, i in enumerate(base_idx)}
        graph_order = sorted(walked, key=lambda i: (-walked[i].score, base_rank.get(i, 10_000), i))[:50]
        fused = rrf([base_idx, graph_order])[:k]
        return [GraphHit(self._hit(i, r + 1), walked[i].score if i in walked else 0, walked[i].paths if i in walked else [])
                for r, i in enumerate(fused)]

    def stats(self) -> dict:
        rel = {}
        for _, kind, _ in self.edges:
            rel[kind] = rel.get(kind, 0) + 1
        return {"rule_cards": len(self.rules), "rule_cards_citing_corpus": len(self.cited),
                "anchor_passages": sum(len(v) for v in self.anchors.values()), "dishes": len(self.dishes),
                "edges": rel, "passages": len(self.p.chunks), "papers": len(self.p.papers)}

    def evidence(self, component: str, diagnosis: str, state: str, stricturing: bool = False, k: int = 5,
                 exclude: set[str] = frozenset(), method: str = "hybrid"):
        """The meal check's quote, chosen from the graph-guided ranking with the same sentence rules."""
        from .passages import query_for

        query = query_for(component, diagnosis, state, stricturing)
        hits = [g.hit for g in self.search(query, k=k, entities=Entities((component,), (), diagnosis, state, stricturing),
                                           method=method)]
        return self.p.evidence(component, diagnosis, state, stricturing, k=k, exclude=exclude, hits=hits)
