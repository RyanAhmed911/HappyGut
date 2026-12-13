"""Passage search over the paper corpus: keyword (BM25), embeddings, and both combined (hybrid).

Everything here is local and deterministic. The index is built offline
(``happygut_pipelines.corpus`` for the passages, ``happygut_api.build_passages`` for context headers and
embeddings) and shipped in ``data/seeds/corpus/``:

- ``chunks.jsonl``: passage ID, paper, section, text
- ``headers.jsonl``: a short context header per passage, written by a model (optional)
- ``vectors.json`` + ``vectors.<variant>.f16``: 768-dimension embeddings, one row per passage (optional)
- ``queries.json``: the embedding of every query the app can ask (optional)

**Queries come from the engine's facts, not from what the person typed** (``query_for``): a food
component, the diagnosis, the disease state and the stricture flag. So no user text or personal data
reaches an embedding service, keyword search works when the person writes in Bangla, and the set of
app queries is finite, so their embeddings are computed once offline and no model is called at runtime.

``Passages.evidence`` returns the best passage and the one sentence in it that matches best, as an
exact quote (reference markers removed, as in the Rule Cards), or nothing when the papers don't
mention the component at all.
"""

from __future__ import annotations

import json
import math
import re
import struct
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .corpus import CORPUS, split_sentences

RRF_K = 60  # reciprocal rank fusion constant (Cormack et al. 2009)
METHODS = ("keyword", "embedding", "hybrid")

# ---------------------------------------------------------------- queries built from engine facts

# The words a paper uses for each engine component. The first group must appear in a quoted sentence.
COMPONENT_TERMS: dict[str, tuple[str, str]] = {
    "fat": ("fat fatty fried", "high-fat diet dietary fat saturated fat fried foods"),
    "insoluble_fibre": ("fibre fiber insoluble roughage", "insoluble fibre dietary fiber vegetables whole grains"),
    "lactose": ("lactose dairy milk", "lactose intolerance dairy products milk"),
    "fructans": ("fructans fructan FODMAP FODMAPs onion garlic wheat", "fructans FODMAP onion garlic wheat"),
    "gos": ("GOS galacto-oligosaccharides FODMAP FODMAPs legumes pulses lentils",
            "galacto-oligosaccharides GOS FODMAP legumes pulses lentils"),
    "polyols": ("polyols polyol sorbitol mannitol FODMAP FODMAPs", "polyols sorbitol mannitol FODMAP"),
    "excess_fructose": ("fructose FODMAP FODMAPs", "excess fructose FODMAP fruit honey"),
    "capsaicin_spice": ("spicy spices spice chilli chili capsaicin pepper", "spicy food chilli spices capsaicin"),
    "alcohol": ("alcohol alcoholic beer wine", "alcohol consumption"),
    "caffeine": ("coffee caffeine tea", "coffee caffeine"),
    "skins_seeds_nuts": ("nuts seeds skins peel stricture strictures obstruction",
                         "nuts seeds fruit skins stricture obstruction"),
    "red_processed_meat": ("meat", "red meat processed meat"),
    "emulsifiers": ("emulsifier emulsifiers additives additive carboxymethylcellulose polysorbate carrageenan",
                    "emulsifiers food additives carboxymethylcellulose polysorbate-80 carrageenan"),
}
# Sentences we never quote to a patient: medicine (project rule 6) and animal or laboratory findings.
_NOT_QUOTED = re.compile(
    r"\b(mice|mouse|murine|rats?|rodents?|piglets?|in vitro|cell lines?|medications?|medicines?|drugs?|mesalazine|mesalamine|"
    r"steroids?|corticosteroids?|prednisolone|budesonide|azathioprine|infliximab|adalimumab|biologics?|5-asa|"
    r"anti-tnf|thiopurines?|methotrexate|vedolizumab|ustekinumab|antibiotics?)\b", re.I)
# A quote should be a finding or advice: not a statement of methods or aims.
_NOT_A_FINDING = re.compile(
    r"\b(participants were|patients were asked|were asked|questionnaire|we aimed|we aim|we seek|this study aims?|the aim of|"
    r"aims? to|we searched|search strategy|were included|were excluded|inclusion criteria|was performed|were recruited|"
    r"data were|this review|in this review|in this article|we discuss|we review|is discussed|are discussed|table|figure)\b", re.I)
# A sentence that opens by pointing back ("This was not observed…") means nothing on its own: never quote it.
_POINTS_BACK = re.compile(r"^\s*(this|these|that|those|it|its|they|their|such|here|similarly|likewise|in contrast|"
                          r"conversely|nevertheless|nonetheless|both|neither|either)\b", re.I)
_OUTCOME = re.compile(
    r"\b(symptoms?|flares?|relapses?|remission|disease activity|risk|inflammation|bloating|pain|diarrh(o)?ea|worsen\w*|"
    r"improv\w*|tolerat\w*|trigger\w*|avoid\w*|associated|linked|reduc\w*|increas\w*)\b", re.I)
_ADVICE = re.compile(r"\b(recommend\w*|advis\w*|suggest\w*|should|limit\w*|restrict\w*|guideline\w*)\b", re.I)
_METHODS_SECTION = re.compile(r"(method|materials|search strategy|statistical|study design|participants|data collection)", re.I)
_UC = re.compile(r"\b(UC|ulcerative colitis)\b")
_CD = re.compile(r"\b(CD|Crohn[’']?s?( disease)?)\b")
_OTHER_DIAGNOSIS = {"CD": _UC, "UC": _CD}
_OWN_DIAGNOSIS = {"CD": _CD, "UC": _UC}
DIAGNOSIS_WORDS = {"CD": "Crohn's disease", "UC": "ulcerative colitis"}
STATE_WORDS = {"remission": "remission", "flare": "active disease flare relapse"}


def query_for(component: str, diagnosis: str, state: str, stricturing: bool = False) -> str:
    """The English search text for one verdict situation. Built from engine facts only."""
    words = COMPONENT_TERMS[component][1]
    stricture = " stricture" if stricturing else ""
    return f"{words} in {DIAGNOSIS_WORDS.get(diagnosis, 'inflammatory bowel disease')}{stricture} " \
           f"during {STATE_WORDS.get(state, state)}: symptoms and dietary advice"


def app_queries() -> dict[str, dict]:
    """Every query the meal check can make: component × diagnosis × state, plus stricturing for the fibre rules."""
    out = {}
    for comp in COMPONENT_TERMS:
        for dx in DIAGNOSIS_WORDS:
            for st in STATE_WORDS:
                for strict in ((False, True) if dx == "CD" and comp in ("insoluble_fibre", "skins_seeds_nuts") else (False,)):
                    key = f"{comp}|{dx}|{st}" + ("|stricturing" if strict else "")
                    out[key] = {"component": comp, "diagnosis": dx, "state": st, "stricturing": strict,
                                "text": query_for(comp, dx, st, strict)}
    return out


# ---------------------------------------------------------------- tokens

_STOP = set("""a an and are as at be been but by can did do does for from had has have how in into is it its of on or
that the their there these this those to was were which while who will with within without than then they them
we our also may might such using used use per vs""".split())
_SYNONYMS = {"fiber": "fibre", "fibers": "fibre", "fibres": "fibre", "chili": "chilli", "chilies": "chilli",
             "chillies": "chilli", "crohn": "crohns", "crohn's": "crohns", "fodmaps": "fodmap", "flares": "flare",
             "relapses": "relapse", "relapsed": "relapse"}


def _stem(w: str) -> str:
    w = _SYNONYMS.get(w, w)
    for suffix, repl in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suffix) and len(w) - len(suffix) >= 4:
            return w[: len(w) - len(suffix)] + repl
    return w


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", text.lower().replace("’", "'"))
    out = []
    for w in words:
        w = w.removesuffix("'s")
        if w in _STOP or len(w) < 2:
            continue
        out.append(_stem(w))
        if "-" in w:
            out += [_stem(p) for p in w.split("-") if p and p not in _STOP and len(p) >= 2]
    return out


class BM25:
    """Okapi BM25 (k1 = 1.5, b = 0.75). Small enough to keep in pure Python for ~1,000 passages."""

    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        self.avg = sum(self.len) / max(1, len(docs))
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        q = Counter(query)
        out = []
        for tf, ln in zip(self.tf, self.len, strict=True):
            s = 0.0
            for t, qn in q.items():
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg)) * qn
            out.append(s)
        return out


# ---------------------------------------------------------------- vectors

def _norm(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def read_f16(path: Path, dims: int) -> list[list[float]]:
    data = path.read_bytes()
    n = len(data) // 2
    flat = struct.unpack(f"<{n}e", data)
    return [list(flat[i: i + dims]) for i in range(0, n, dims)]


def write_f16(path: Path, rows: list[list[float]]) -> None:
    flat = [x for r in rows for x in r]
    path.write_bytes(struct.pack(f"<{len(flat)}e", *flat))


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def rrf(rankings: list[list[int]], k: int = RRF_K) -> list[int]:
    score: dict[int, float] = {}
    for ranking in rankings:
        for rank, i in enumerate(ranking):
            score[i] = score.get(i, 0.0) + 1.0 / (k + rank + 1)
    return sorted(score, key=lambda i: -score[i])


# ---------------------------------------------------------------- the index

@dataclass(frozen=True)
class Hit:
    id: str
    pmcid: str
    section: str
    text: str
    rank: int


@dataclass(frozen=True)
class Quote:
    """One passage chosen as evidence, with the sentence to show and its paper."""

    id: str
    sentence: str
    pmcid: str
    citation: str
    doi: str
    pmid: str
    licence: str
    url: str
    section: str


def _matrix(rows: list[list[float]]):
    """Rows as a normalised float32 numpy matrix when numpy is installed (the Docker image has it), else lists."""
    try:
        import numpy as np  # noqa: PLC0415
    except ImportError:
        return [_norm(r) for r in rows]
    m = np.asarray(rows, dtype=np.float32)
    return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


def _scores(matrix, qv: list[float]) -> list[float]:
    if isinstance(matrix, list):
        return [_dot(qv, r) for r in matrix]
    import numpy as np  # noqa: PLC0415

    return (matrix @ np.asarray(qv, dtype=np.float32)).tolist()


class Passages:
    """``all_variants``: load every embedding variant (the evaluation); the app loads only the one it uses,
    to keep memory small on the 512 MB free server."""

    def __init__(self, corpus: Path = CORPUS, variant: str | None = None, all_variants: bool = False):
        self.corpus = corpus
        self.chunks = [json.loads(line) for line in (corpus / "chunks.jsonl").read_text(encoding="utf-8").splitlines() if line]
        self.papers = {p["pmcid"]: p for p in json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))["papers"]}
        self.ids = [c["id"] for c in self.chunks]
        self.headers: dict[str, str] = {}
        hp = corpus / "headers.jsonl"
        if hp.exists():
            for line in hp.read_text(encoding="utf-8").splitlines():
                if line:
                    h = json.loads(line)
                    self.headers[h["id"]] = h["header"]
        self._bm25: dict[bool, BM25] = {}
        self.vectors: dict[str, object] = {}
        self.dims = 0
        self.embedding_model = ""
        self._ranked: dict[tuple[str, str], list[int]] = {}
        vp = corpus / "vectors.json"
        available: list[str] = []
        if vp.exists():
            meta = json.loads(vp.read_text(encoding="utf-8"))
            if meta.get("ids") == self.ids:  # stale vectors (passages changed) are ignored, never misaligned
                self.dims = meta["dims"]
                self.embedding_model = meta.get("model", "")
                available = [n for n in meta.get("variants", []) if (corpus / f"vectors.{n}.f16").exists()]
        # Headers are used only when every passage has one, so all passages are searched the same way.
        self.headers_complete = bool(self.chunks) and all(i in self.headers for i in self.ids)
        self.variant = variant or ("headers" if "headers" in available and self.headers_complete else
                                   "plain" if "plain" in available else "")
        for name in available if all_variants else [self.variant] if self.variant else []:
            self.vectors[name] = _matrix(read_f16(corpus / f"vectors.{name}.f16", self.dims))
        self.query_vectors: dict[str, list[float]] = {}
        qp = corpus / "queries.json"
        if qp.exists():
            q = json.loads(qp.read_text(encoding="utf-8"))
            self.query_vectors = {t: _norm(v) for t, v in q.get("vectors", {}).items()}

    # ---- keyword
    def _doc(self, i: int, with_header: bool) -> str:
        c = self.chunks[i]
        head = self.headers.get(c["id"], "") if with_header else ""
        title = self.papers.get(c["pmcid"], {}).get("title", "")
        return f"{title} {c['section']} {head} {c['text']}"

    def bm25(self, with_header: bool = False) -> BM25:
        if with_header not in self._bm25:
            self._bm25[with_header] = BM25([tokens(self._doc(i, with_header)) for i in range(len(self.chunks))])
        return self._bm25[with_header]

    def keyword(self, query: str, k: int = 20, with_header: bool = False) -> list[int]:
        s = self.bm25(with_header).scores(tokens(query))
        order = sorted(range(len(s)), key=lambda i: -s[i])
        return [i for i in order[:k] if s[i] > 0]

    # ---- embeddings
    def embedding(self, query: str, k: int = 20, variant: str | None = None,
                  embed: Callable[[str], list[float]] | None = None) -> list[int]:
        name = variant or self.variant
        rows = self.vectors.get(name)
        if rows is None:
            return []
        cached = self._ranked.get((query, name))
        if cached is None:
            qv = self.query_vectors.get(query)
            if qv is None and embed is not None:
                qv = _norm(embed(query))
            if qv is None:
                return []
            s = _scores(rows, qv)
            cached = sorted(range(len(s)), key=lambda i: -s[i])[:50]
            if query in self.query_vectors:  # the app's own queries: rank once, reuse
                self._ranked[(query, name)] = cached
        return cached[:k]

    def search(self, query: str, k: int = 10, method: str = "hybrid", headers: bool | None = None,
               embed: Callable[[str], list[float]] | None = None) -> list[Hit]:
        """``method``: keyword | embedding | hybrid. ``headers``: use the context headers (default: when built)."""
        use_headers = (self.variant == "headers") if headers is None else headers
        variant = "headers" if use_headers else "plain"
        if method == "keyword":
            order = self.keyword(query, k, use_headers)
        elif method == "embedding":
            order = self.embedding(query, k, variant, embed)
        else:
            kw = self.keyword(query, 50, use_headers)
            em = self.embedding(query, 50, variant, embed)
            order = rrf([kw, em] if em else [kw])[:k]
        return [Hit(self.ids[i], self.chunks[i]["pmcid"], self.chunks[i]["section"], self.chunks[i]["text"], r + 1)
                for r, i in enumerate(order[:k])]

    # ---- evidence for the explanation
    def sentence_score(self, sentence: str, component: str, query: str, diagnosis: str = "") -> float:
        """How well one sentence can stand as the quote: it must name the component; findings and advice about
        symptoms or the disease score higher; methods, aims and numbers-only statements score lower. 0 = never."""
        toks = set(tokens(sentence))
        must = set(tokens(COMPONENT_TERMS[component][0]))
        words = len(sentence.split())
        if not toks & must or words < 8 or len(sentence) > 420 or _NOT_QUOTED.search(sentence) or \
                _NOT_A_FINDING.search(sentence) or _POINTS_BACK.match(sentence):
            return 0.0
        idf = self.bm25().idf
        q = set(tokens(query))
        score = sum(idf.get(t, 0.0) for t in toks & q) + 2 * sum(idf.get(t, 0.0) for t in toks & must)
        if _OUTCOME.search(sentence):
            score *= 1.6
        if _ADVICE.search(sentence):
            score *= 1.3
        if len(re.findall(r"\d", sentence)) > 12:  # mostly statistics: hard to read as a quote
            score *= 0.6
        other = _OTHER_DIAGNOSIS.get(diagnosis)
        if other and other.search(sentence) and not _OWN_DIAGNOSIS[diagnosis].search(sentence):
            score *= 0.3  # a study of the other disease only: a weaker quote for this person
        return score

    def best_sentence(self, text: str, component: str, query: str) -> str | None:
        """The sentence of a passage that can best stand as the quote, or None."""
        scored = [(self.sentence_score(s, component, query), s) for s in split_sentences(text)]
        best = max(scored, default=(0.0, None))
        return best[1] if best[0] > 0 else None

    def evidence(self, component: str, diagnosis: str, state: str, stricturing: bool = False,
                 k: int = 5, exclude: set[str] = frozenset(), method: str = "hybrid",
                 hits: list[Hit] | None = None) -> Quote | None:
        """The best quote for one verdict situation, or None when no top passage has a quotable sentence.

        Looks at the top ``k`` passages, skipping methods sections; a sentence's score is weighted by its
        passage's rank (1, 1/2, 1/3 …) so a strong sentence in the second passage can beat a weak one in the
        first. ``exclude`` skips papers (PMCIDs) already shown, so two dishes don't repeat one quote. ``hits``: a
        ranking from elsewhere (the graph-guided search) instead of this index's own."""
        query = query_for(component, diagnosis, state, stricturing)
        best: tuple[float, Hit, str] | None = None
        for hit in (hits[:k] if hits is not None else self.search(query, k=k, method=method)):
            if hit.pmcid in exclude or _METHODS_SECTION.search(hit.section):
                continue
            for sentence in split_sentences(hit.text):
                score = self.sentence_score(sentence, component, query, diagnosis) / hit.rank ** 0.5
                if score > 0 and (best is None or score > best[0]):
                    best = (score, hit, sentence)
        if best is None:
            return None
        _, hit, sentence = best
        p = self.papers[hit.pmcid]
        return Quote(id=hit.id, sentence=sentence, pmcid=hit.pmcid, citation=p["citation"], doi=p["doi"],
                     pmid=p["pmid"], licence=p["licence"], url=p["url"], section=hit.section)


    def quotes(self, query: str, k: int = 2, embed: Callable[[str], list[float]] | None = None) -> list[Quote]:
        """Up to ``k`` quotes, one per paper, for a free-form topic (the assistant's research questions): the
        sentence of each top passage that shares most rare words with the query and isn't about methods,
        medicine or animals."""
        q = set(tokens(query))
        idf = self.bm25().idf
        out: list[Quote] = []
        for hit in self.search(query, k=8, embed=embed):
            if any(x.pmcid == hit.pmcid for x in out) or _METHODS_SECTION.search(hit.section):
                continue
            best, best_score = None, 0.0
            for sentence in split_sentences(hit.text):
                if len(sentence.split()) < 8 or len(sentence) > 420 or _NOT_QUOTED.search(sentence) or \
                        _NOT_A_FINDING.search(sentence) or _POINTS_BACK.match(sentence):
                    continue
                score = sum(idf.get(t, 0.0) for t in set(tokens(sentence)) & q) * (1.4 if _OUTCOME.search(sentence) else 1.0)
                if score > best_score:
                    best, best_score = sentence, score
            if best:
                paper = self.papers[hit.pmcid]
                out.append(Quote(id=hit.id, sentence=best, pmcid=hit.pmcid, citation=paper["citation"], doi=paper["doi"],
                                 pmid=paper["pmid"], licence=paper["licence"], url=paper["url"], section=hit.section))
            if len(out) >= k:
                break
        return out


@lru_cache(maxsize=1)
def load(corpus: Path = CORPUS) -> Passages:
    return Passages(corpus)
