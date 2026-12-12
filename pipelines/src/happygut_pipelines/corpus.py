"""Paper corpus for retrieval: fetch open-access papers, check their licence, split them into passages.

Reads ``data/seeds/corpus/sources.yaml`` (the papers we chose), downloads each paper's JATS XML from
Europe PMC (cached in ``data/corpus_raw/``, not committed), keeps it only if the XML itself carries a
CC BY or CC0 licence, and writes:

- ``data/seeds/corpus/manifest.json``: one entry per paper (citation, DOI, PMID, licence, retrieval date);
- ``data/seeds/corpus/chunks.jsonl``: passages of about 120-320 words, split by section, with reference
  markers, tables and figure captions removed. IDs look like ``paper:PMC7650696#12``.

Context headers and embeddings are made from these chunks by the API package
(``happygut_api.build_passages``), because they need model keys.

    cd pipelines
    uv run python -m happygut_pipelines.corpus            # fetch what isn't cached, then chunk
    uv run python -m happygut_pipelines.corpus --offline  # chunk the cached XML only
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / "data" / "seeds" / "corpus"
RAW = ROOT / "data" / "corpus_raw"
FULLTEXT = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
XLINK = "{http://www.w3.org/1999/xlink}href"

MIN_WORDS, TARGET_WORDS, MAX_WORDS = 120, 220, 320
# Sections that are about the paper, not its findings.
SKIP_SECTIONS = re.compile(r"(author|funding|conflict|competing|acknowledg|abbreviation|supplementary|data availability|"
                           r"institutional review|informed consent|ethics|contribution)", re.I)
_SENT_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[])")


@dataclass
class Paper:
    pmcid: str
    title: str
    authors: str
    journal: str
    year: str
    doi: str
    pmid: str
    licence: str
    licence_url: str

    def citation(self) -> str:
        return f"{self.authors}. {self.title} {self.journal}. {self.year}."


# ---------------------------------------------------------------- licence

def licence_of(root: ET.Element) -> tuple[str, str]:
    """(name, url) of the article's licence, or ("", "") when the XML carries none we accept.

    Accepted: CC BY (any version) and CC0. Rejected: NC, ND and SA variants, and publisher licences."""
    for lic in root.iter("license"):
        urls = [e.get(XLINK, "") for e in lic.iter() if e.get(XLINK)]
        urls += [lic.get(XLINK, "")]
        urls += ["".join(e.itertext()) for e in lic.iter() if e.tag.endswith("license_ref")]
        text = " ".join(lic.itertext())
        for url in [u.strip() for u in urls if u] + [text]:
            low = url.lower()
            if "publicdomain/zero" in low:
                return "CC0 1.0", url
            m = re.search(r"creativecommons\.org/licenses/([a-z-]+)/(\d\.\d)", low)
            if m:
                kind, version = m.groups()
                return (f"CC BY {version}", url) if kind == "by" else ("", "")
        if re.search(r"creative commons attribution(?! ?-? ?non)(?! ?-? ?no ?deriv)(?! ?-? ?share)", text.lower()) \
                and "noncommercial" not in text.lower() and "non-commercial" not in text.lower():
            return "CC BY", ""
    return "", ""


# ---------------------------------------------------------------- parsing

def _text(el: ET.Element | None) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


def _clean(el: ET.Element) -> str:
    """Paragraph text without reference markers, tables, figures, footnotes or formulas."""
    el = ET.fromstring(ET.tostring(el))  # a copy we can prune
    for parent in list(el.iter()):
        for child in list(parent):
            tag = child.tag.split("}")[-1]
            if tag in ("table-wrap", "fig", "fn", "disp-formula", "table", "graphic", "supplementary-material") or \
                    (tag == "xref" and child.get("ref-type") in ("bibr", "fig", "table", "fn", "supplementary-material")):
                kids = list(parent)
                i = kids.index(child)
                tail = child.tail or ""  # the text after the removed element stays
                if i > 0:
                    kids[i - 1].tail = (kids[i - 1].tail or "") + tail
                else:
                    parent.text = (parent.text or "") + tail
                parent.remove(child)
    text = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
    text = re.sub(r"\[\s*[,;–\-\s]*\]", "", text)  # "[]" or "[, ]" left by removed markers
    text = re.sub(r"\(\s*[,;–\-\s]*\)", "", text)
    text = re.sub(r"\(\s*[;,]\s*", "(", text)  # "(; pooled OR" left by a removed figure reference
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r",(\s*,)+", ",", text)  # "flare,,," left by removed reference markers
    text = re.sub(r",\s*([.;:])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def paper_meta(root: ET.Element, pmcid: str) -> Paper:
    meta = root.find(".//article-meta")
    ids = {e.get("pub-id-type"): (e.text or "").strip() for e in meta.findall("article-id")} if meta is not None else {}
    names = []
    for group in root.findall(".//article-meta//contrib-group"):
        if group.get("content-type") not in (None, "author", "authors"):
            continue
        for c in group.findall("contrib"):
            if c.get("contrib-type") not in (None, "author"):
                continue
            sur = _text(c.find(".//surname"))
            given = _text(c.find(".//given-names"))
            if sur:
                initials = "".join(w[0] for w in re.split(r"[\s-]+", given) if w)
                names.append(f"{sur} {initials}".strip())
    authors = names[0] + (" et al" if len(names) > 1 else "") if names else "Anonymous"
    year = ""
    for d in root.findall(".//article-meta/pub-date"):
        year = _text(d.find("year")) or year
        if year:
            break
    lic, url = licence_of(root)
    title = _text(root.find(".//article-meta/title-group/article-title"))
    title = title if title.endswith((".", "?", "!")) else f"{title}."
    return Paper(pmcid=pmcid, title=title, authors=authors, journal=_text(root.find(".//journal-meta//journal-title")),
                 year=year, doi=ids.get("doi", ""), pmid=ids.get("pmid", ""), licence=lic, licence_url=url)


def sections(root: ET.Element) -> list[tuple[str, list[str]]]:
    """(section title, paragraphs) in reading order: the abstract, then each body section (nested titles joined)."""
    out: list[tuple[str, list[str]]] = []
    abstract = root.find(".//article-meta/abstract")
    if abstract is not None:
        paras = [_clean(p) for p in abstract.iter("p")]
        out.append(("Abstract", [p for p in paras if p]))

    def walk(sec: ET.Element, trail: list[str]) -> None:
        title = _text(sec.find("title"))
        path = [*trail, title] if title else trail
        if any(SKIP_SECTIONS.search(t) for t in path):
            return
        paras = [_clean(p) for p in sec.findall("p")]
        paras = [p for p in paras if len(p.split()) >= 8]
        if paras:
            out.append((" › ".join(path) or "Body", paras))
        for sub in sec.findall("sec"):
            walk(sub, path)

    body = root.find(".//body")
    if body is not None:
        loose = [_clean(p) for p in body.findall("p")]
        loose = [p for p in loose if len(p.split()) >= 8]
        if loose:
            out.append(("Body", loose))
        for sec in body.findall("sec"):
            walk(sec, [])
    return out


def split_sentences(text: str) -> list[str]:
    """Sentence split for quoting. Conservative: splits only before a capital letter or bracket."""
    parts = _SENT_END.split(text.strip())
    out: list[str] = []
    for p in parts:
        # "et al. Smith" and "e.g. The" are not sentence ends
        if out and re.search(r"(\bet al|\be\.g|\bi\.e|\bvs|\bFig|\bNo|\bapprox)\.$", out[-1]):
            out[-1] = f"{out[-1]} {p}"
        else:
            out.append(p)
    return [s.strip() for s in out if s.strip()]


def chunk_section(paras: list[str]) -> list[str]:
    """Group paragraphs into passages of about TARGET_WORDS; split a long paragraph at sentence ends."""
    pieces: list[str] = []
    for p in paras:
        if len(p.split()) <= MAX_WORDS:
            pieces.append(p)
            continue
        buf: list[str] = []
        for s in split_sentences(p):
            if buf and len(" ".join([*buf, s]).split()) > TARGET_WORDS:
                pieces.append(" ".join(buf))
                buf = []
            buf.append(s)
        if buf:
            pieces.append(" ".join(buf))
    chunks: list[str] = []
    buf = []
    for piece in pieces:
        if buf and len(" ".join([*buf, piece]).split()) > MAX_WORDS:
            chunks.append(" ".join(buf))
            buf = []
        buf.append(piece)
        if len(" ".join(buf).split()) >= TARGET_WORDS:
            chunks.append(" ".join(buf))
            buf = []
    if buf:
        if chunks and len(" ".join(buf).split()) < MIN_WORDS and len(f"{chunks[-1]} {' '.join(buf)}".split()) <= MAX_WORDS:
            chunks[-1] = f"{chunks[-1]} {' '.join(buf)}"
        else:
            chunks.append(" ".join(buf))
    return chunks


def chunk_paper(root: ET.Element, pmcid: str) -> list[dict]:
    out = []
    for title, paras in sections(root):
        for text in chunk_section(paras):
            out.append({"id": f"paper:{pmcid}#{len(out) + 1}", "pmcid": pmcid, "section": title, "text": text})
    return out


# ---------------------------------------------------------------- fetch and build

def fetch(pmcid: str, raw: Path = RAW) -> Path:
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{pmcid}.xml"
    if path.exists() and path.stat().st_size > 1000:
        return path
    req = urllib.request.Request(FULLTEXT.format(pmcid=pmcid), headers={"User-Agent": "happygut-corpus"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                path.write_bytes(r.read())
            return path
        except Exception:  # noqa: BLE001 — retried, then reported by the caller
            if attempt == 2:
                raise
            time.sleep(3)
    return path


def sources(corpus: Path = CORPUS) -> list[dict]:
    return yaml.safe_load((corpus / "sources.yaml").read_text(encoding="utf-8"))["papers"]


def build(offline: bool = False, corpus: Path = CORPUS, raw: Path = RAW) -> tuple[list[dict], list[dict], list[str]]:
    papers, chunks, dropped = [], [], []
    for src in sources(corpus):
        pmcid = src["pmcid"]
        path = raw / f"{pmcid}.xml"
        if not offline:
            try:
                path = fetch(pmcid, raw)
            except Exception as exc:  # noqa: BLE001
                dropped.append(f"{pmcid}: download failed ({type(exc).__name__})")
                continue
        if not path.exists():
            dropped.append(f"{pmcid}: not cached")
            continue
        root = ET.fromstring(path.read_bytes())
        if root.find(".//body") is None:
            dropped.append(f"{pmcid}: no full text in the XML")
            continue
        meta = paper_meta(root, pmcid)
        if not meta.licence:
            dropped.append(f"{pmcid}: the XML carries no CC BY or CC0 licence")
            continue
        cs = chunk_paper(root, pmcid)
        papers.append({**meta.__dict__, "citation": meta.citation(), "rule_card": src.get("rule_card", ""),
                       "topic": src.get("topic", ""), "chunks": len(cs),
                       "url": f"https://europepmc.org/article/PMC/{pmcid}",
                       "retrieved": date.fromtimestamp(path.stat().st_mtime).isoformat()})
        chunks += cs
    return papers, chunks, dropped


def write(papers: list[dict], chunks: list[dict], corpus: Path = CORPUS) -> None:
    (corpus / "manifest.json").write_text(json.dumps({"papers": papers}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with (corpus / "chunks.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use the cached XML only")
    args = parser.parse_args()
    papers, chunks, dropped = build(offline=args.offline)
    write(papers, chunks)
    words = sum(len(c["text"].split()) for c in chunks)
    print(f"{len(papers)} papers, {len(chunks)} passages, {words:,} words → {(CORPUS / 'chunks.jsonl').relative_to(ROOT)}")
    for d in dropped:
        print("dropped", d)


if __name__ == "__main__":
    main()
