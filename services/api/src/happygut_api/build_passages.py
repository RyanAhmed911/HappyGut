"""Build the model-made parts of the passage index: context headers and embeddings (offline, once).

Run after ``happygut_pipelines.corpus`` has written ``data/seeds/corpus/chunks.jsonl``:

    cd services/api
    uv run python -m happygut_api.build_passages headers   # ~40 min: one Gemma 4 call per passage, 25 a minute (prompt g1-context-header)
    uv run python -m happygut_api.build_passages embed     # a few minutes: gemini-embedding-001, 768 dimensions
    uv run python -m happygut_api.build_passages queries   # the app's and the evaluation's queries

Headers are appended to ``headers.jsonl`` as they come, so a stopped run resumes where it left off.
Embeddings are made twice: of the passage alone (``plain``) and of header + passage (``headers``), so the
evaluation can measure what the headers add. Queries are embedded once here, so the app calls no model at
runtime. Only paper text and engine-made queries are sent; no user text, no personal data.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time

import httpx

from happygut_pipelines.corpus import CORPUS
from happygut_pipelines.passages import Passages, app_queries, write_f16

from .prompts import load_prompt
from .settings import get_settings

API = "https://generativelanguage.googleapis.com/v1beta/models"
EMBED_MODEL = "gemini-embedding-001"
DIMS = 768
HEADER_MODEL = "gemma-4-31b-it"  # largest free daily quota on Google AI Studio; the prompt was written for qwen3:14b locally
HEADER_RPM = 25
PARALLEL = 24  # Gemma 4 answers in 20-80 s, so many requests wait at once


def _key() -> str:
    key = get_settings().gemini_api_key
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set in the repo-root .env")
    return key


# ---------------------------------------------------------------- context headers

def _section_text(chunks: list[dict], i: int, words: int = 500) -> str:
    """The text around a passage in its own section, about ``words`` long."""
    c = chunks[i]
    same = [x["text"] for x in chunks if x["pmcid"] == c["pmcid"] and x["section"] == c["section"]]
    text = " ".join(same).split()
    return " ".join(text[:words]) + (" …" if len(text) > words else "")


async def _generate(client: httpx.AsyncClient, key: str, prompt: str, model: str = HEADER_MODEL) -> str:
    for attempt in range(6):
        try:
            config = {"temperature": 0.1, "maxOutputTokens": 2048}
            if model.startswith("gemma"):
                config["thinkingConfig"] = {"thinkingLevel": "minimal"}
            r = await client.post(f"{API}/{model}:generateContent", headers={"x-goog-api-key": key}, timeout=180,
                                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": config})
        except httpx.TimeoutException:
            continue
        if r.status_code == 200:
            parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
            text = " ".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            return re.sub(r"\s+", " ", text.strip('"'))
        if r.status_code in (429, 500, 503, 504):
            await asyncio.sleep(min(60, 8 * (attempt + 1)))
            continue
        r.raise_for_status()
    raise RuntimeError(f"{model}: no answer after retries")


async def headers(limit: int | None = None, model: str = HEADER_MODEL, reverse: bool = False, out_name: str = "headers.jsonl") -> None:
    """``reverse`` with another ``model`` and ``out_name`` runs a second worker from the end of the list when the
    first model is slow; ``merge`` then folds its file into headers.jsonl."""
    key = _key()
    p = Passages(CORPUS)
    prompt = load_prompt(get_settings().prompts_dir, "g1-context-header", 1)
    out = CORPUS / out_name
    done = set(p.headers) | {json.loads(x)["id"] for f in CORPUS.glob("headers.*.jsonl")
                             for x in f.read_text(encoding="utf-8").splitlines() if x}
    todo = [i for i, c in enumerate(p.chunks) if c["id"] not in done]
    todo = (todo[::-1] if reverse else todo)[:limit]
    print(f"{len(done)} headers already, {len(todo)} to write with {model}")
    started = time.time()
    lock = asyncio.Lock()  # one request may start every 60 / HEADER_RPM seconds; up to PARALLEL wait for answers
    gate = asyncio.Semaphore(PARALLEL)
    next_start = [time.time()]
    written = [0]

    async def one(client: httpx.AsyncClient, f, i: int) -> None:
        c = p.chunks[i]
        paper = p.papers[c["pmcid"]]
        text = prompt.render(source_citation=paper["citation"], section=c["section"],
                             section_text=_section_text(p.chunks, i), chunk_text=c["text"])
        async with gate:
            async with lock:
                wait = next_start[0] - time.time()
                if wait > 0:
                    await asyncio.sleep(wait)
                next_start[0] = time.time() + 60.0 / HEADER_RPM
            try:
                if p.chunks[i]["id"] in _written_ids():
                    return  # the other worker got here first
                header = await _generate(client, key, text, model)
            except Exception as exc:  # noqa: BLE001 — skip this passage; a rerun fills it in
                print(f"  {c['id']}: {type(exc).__name__}", flush=True)
                return
        if header:
            f.write(json.dumps({"id": c["id"], "header": header, "model": model, "prompt": prompt.ref},
                               ensure_ascii=False) + "\n")
            f.flush()
            written[0] += 1
            if written[0] % 25 == 0:
                print(f"  {written[0]}/{len(todo)} in {round(time.time() - started)} s", flush=True)

    async with httpx.AsyncClient() as client:
        with out.open("a", encoding="utf-8", newline="\n") as f:
            await asyncio.gather(*(one(client, f, i) for i in todo))
    print(f"wrote {written[0]} headers in {round(time.time() - started)} s")


def _written_ids() -> set[str]:
    return {json.loads(x)["id"] for f in [CORPUS / "headers.jsonl", *CORPUS.glob("headers.*.jsonl")] if f.exists()
            for x in f.read_text(encoding="utf-8").splitlines() if x}


def merge() -> None:
    """Fold the second worker's files into headers.jsonl, in passage order, keeping the first header per passage."""
    p = Passages(CORPUS)
    rows: dict[str, dict] = {}
    for f in [CORPUS / "headers.jsonl", *sorted(CORPUS.glob("headers.*.jsonl"))]:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line:
                row = json.loads(line)
                rows.setdefault(row["id"], row)
    with (CORPUS / "headers.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for i in p.ids:
            if i in rows:
                f.write(json.dumps(rows[i], ensure_ascii=False) + "\n")
    for f in CORPUS.glob("headers.*.jsonl"):
        f.unlink()
    print(f"{sum(1 for i in p.ids if i in rows)} of {len(p.ids)} passages have a header")


# ---------------------------------------------------------------- embeddings

def _embed(client: httpx.Client, key: str, texts: list[str], task: str) -> list[list[float]]:
    out: list[list[float]] = []
    for start in range(0, len(texts), 40):  # ~12k tokens a batch: under the free per-minute token limit
        if start:
            time.sleep(15)
        batch = texts[start:start + 40]
        body = {"requests": [{"model": f"models/{EMBED_MODEL}", "content": {"parts": [{"text": t}]},
                              "taskType": task, "outputDimensionality": DIMS} for t in batch]}
        for attempt in range(12):
            r = client.post(f"{API}/{EMBED_MODEL}:batchEmbedContents", headers={"x-goog-api-key": key}, json=body, timeout=120)
            if r.status_code == 200:
                out += [e["values"] for e in r.json()["embeddings"]]
                break
            if r.status_code in (429, 500, 503):
                time.sleep(min(90, 15 * (attempt + 1)))
                continue
            r.raise_for_status()
        else:
            raise RuntimeError(f"{EMBED_MODEL}: no answer after retries")
        print(f"  {len(out)}/{len(texts)}")
    return out


def embed(force: bool = False) -> None:
    """Embed each variant not built yet for the current passages (``force``: rebuild all)."""
    key = _key()
    p = Passages(CORPUS)
    old = json.loads((CORPUS / "vectors.json").read_text(encoding="utf-8")) if (CORPUS / "vectors.json").exists() else {}
    have = [] if force or old.get("ids") != p.ids else [v for v in old.get("variants", []) if (CORPUS / f"vectors.{v}.f16").exists()]
    variants = {"plain": [c["text"] for c in p.chunks]}
    if len(p.headers) == len(p.chunks):
        variants["headers"] = [f"{p.headers[c['id']]}\n\n{c['text']}" for c in p.chunks]
    else:
        print(f"only {len(p.headers)} of {len(p.chunks)} headers: embedding the plain passages only")
    with httpx.Client() as client:
        for name, texts in variants.items():
            if name in have:
                print(f"{name}: already built")
                continue
            print(f"embedding {len(texts)} passages ({name})")
            write_f16(CORPUS / f"vectors.{name}.f16", _embed(client, key, texts, "RETRIEVAL_DOCUMENT"))
            have.append(name)
            (CORPUS / "vectors.json").write_text(json.dumps({"model": EMBED_MODEL, "dims": DIMS, "variants": have,
                                                             "ids": p.ids}, indent=0) + "\n", encoding="utf-8")


def queries(extra: list[str] | None = None) -> None:
    """Embed the app's queries and the evaluation's questions (``evals/sets/rag_questions.json``)."""
    from .evaluate_rag import QUESTIONS  # noqa: PLC0415

    texts = [q["text"] for q in app_queries().values()]
    if QUESTIONS.exists():
        texts += [q["query"] for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]]
    texts = list(dict.fromkeys([*texts, *(extra or [])]))
    with httpx.Client() as client:
        vectors = _embed(client, _key(), texts, "RETRIEVAL_QUERY")
    path = CORPUS / "queries.json"
    path.write_text(json.dumps({"model": EMBED_MODEL, "dims": DIMS,
                                "vectors": {t: [round(x, 5) for x in v] for t, v in zip(texts, vectors, strict=True)}},
                               ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(texts)} queries → {path}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["headers", "merge", "embed", "queries"])
    parser.add_argument("--limit", type=int, help="headers: only this many passages")
    parser.add_argument("--model", default=HEADER_MODEL, help="headers: the model that writes them")
    parser.add_argument("--reverse", action="store_true", help="headers: start from the last passage (a second worker)")
    parser.add_argument("--force", action="store_true", help="embed: rebuild every variant")
    args = parser.parse_args()
    if args.step == "headers":
        second = args.reverse
        asyncio.run(headers(args.limit, args.model, second, "headers.part2.jsonl" if second else "headers.jsonl"))
    elif args.step == "merge":
        merge()
    elif args.step == "embed":
        embed(args.force)
    else:
        queries()


if __name__ == "__main__":
    main()
