"""Human review of AI outputs: a blind grading sheet, and agreement with the LLM judge once people have graded it.

Two parts, both things a person can judge from the sheet alone:

- **passage**: 30 paper passages from the search evaluation, 10 for each grade the LLM judge gave (0, 1, 2), each
  with the question it was retrieved for. The grader gives 0, 1 or 2 on the same scale the judge used
  (``evaluate_rag.JUDGE_PROMPT``) without seeing the judge's grade. Result: exact agreement and Cohen's κ against the
  judge, beside the judge-vs-second-judge κ already in ``evals/RAG.md``.
- **answer**: the 28 Ask HappyGut answers exactly as the app showed them (``evals/assistant.json``). The grader marks
  each 1 (acceptable) or 0 against the rubric in ``evals/HUMAN_REVIEW.md``. Result: share judged acceptable, and the
  answers the automatic answer check let through that a person rejected.

Run from ``services/api``::

    uv run python -m happygut_api.human_review export   # writes evals/human_review/sheet.csv and key.json
    uv run python -m happygut_api.human_review score    # reads evals/human_review/graded/*.csv, writes results.json

The sheet is frozen once written (``export`` won't replace it without ``--force``). Each grader copies ``sheet.csv`` to ``graded/<initials>.csv``, fills the ``grade`` column (and ``comment`` if useful),
and doesn't open ``key.json``. Graders are team members unless the report says otherwise; this is not clinical review.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

from .evaluate_rag import kappa, questions
from .settings import REPO_ROOT

EVALS = REPO_ROOT / "evals"
DIR = EVALS / "human_review"
CHUNKS = REPO_ROOT / "data" / "seeds" / "corpus" / "chunks.jsonl"
COLUMNS = ["item", "part", "language", "question", "text", "grade", "comment"]
ALLOWED = {"passage": {"0", "1", "2"}, "answer": {"0", "1"}}
PER_GRADE = 10
SEED = 20261213


def build(evals: Path = EVALS, chunks: Path = CHUNKS, seed: int = SEED) -> tuple[list[dict], dict]:
    """The blind sheet rows and the key (LLM judge grades and automatic checks), deterministic for a seed."""
    rng = random.Random(seed)
    labels = json.loads((evals / "rag_labels.json").read_text(encoding="utf-8"))
    situation = {q["id"]: q for q in questions()}
    text = {c["id"]: c["text"] for c in map(json.loads, chunks.read_text(encoding="utf-8").splitlines()) if c}
    pairs = sorted((qid, pid, g) for qid, grades in labels["grades"].items() if qid in situation
                   for pid, g in grades.items() if pid in text)
    picked = []
    for grade in (0, 1, 2):
        pool = [p for p in pairs if p[2] == grade]
        picked += rng.sample(pool, min(PER_GRADE, len(pool)))
    rng.shuffle(picked)

    rows, key = [], {}
    for i, (qid, pid, g) in enumerate(picked, 1):
        item = f"P{i:02d}"
        q = situation[qid]
        rows.append({"item": item, "part": "passage", "language": q["lang"], "question": q["situation"],
                     "text": text[pid], "grade": "", "comment": ""})
        key[item] = {"part": "passage", "question_id": qid, "passage": pid, "judge": g,
                     "second_judge": labels.get("second", {}).get(qid, {}).get(pid)}

    assistant = json.loads((evals / "assistant.json").read_text(encoding="utf-8"))
    for i, r in enumerate(assistant["rows"], 1):
        item = f"A{i:02d}"
        rows.append({"item": item, "part": "answer", "language": r["lang"], "question": r["question"],
                     "text": r["answer"], "grade": "", "comment": ""})
        key[item] = {"part": "answer", "id": r["id"], "source": r["source"], "safety": r["safety"],
                     "auto_problems": r["problems"],
                     "auto_pass": r["source"] == "model" and not r["problems"] if not r["safety"] else None}
    meta = {"seed": seed, "judge": labels["judge"], "assistant_date": assistant["date"], "assistant_file": "assistant.json",
            "assistant_models": assistant.get("models", {}), "items": key}
    return rows, meta


def export(out: Path = DIR, force: bool = False) -> tuple[Path, Path]:
    """Write the sheet once. It is then frozen: new judge grades would change the sample under graders, so an
    existing sheet is only replaced with ``force`` (and then any grades already given no longer match)."""
    if (out / "sheet.csv").exists() and not force:
        raise FileExistsError(f"{out / 'sheet.csv'} exists and may be being graded; use --force to replace it")
    rows, meta = build()
    out.mkdir(parents=True, exist_ok=True)
    (out / "graded").mkdir(exist_ok=True)
    sheet = out / "sheet.csv"
    with sheet.open("w", encoding="utf-8-sig", newline="") as f:  # BOM so Excel shows Bangla correctly
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    key = out / "key.json"
    key.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return sheet, key


def read_graded(path: Path, meta: dict) -> dict[str, int]:
    grades = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            item, grade = row["item"].strip(), row["grade"].strip()
            if not grade:
                continue
            part = meta["items"].get(item, {}).get("part")
            if part is None:
                raise ValueError(f"{path.name}: unknown item {item}")
            if grade not in ALLOWED[part]:
                raise ValueError(f"{path.name}: {item} grade {grade!r} not in {sorted(ALLOWED[part])}")
            grades[item] = int(grade)
    return grades


def score(graded_dir: Path = DIR / "graded", key_path: Path = DIR / "key.json") -> dict:
    meta = json.loads(key_path.read_text(encoding="utf-8"))
    items = meta["items"]
    graders = {p.stem: read_graded(p, meta) for p in sorted(graded_dir.glob("*.csv"))}
    out: dict = {"graders": {}, "status": "pending" if not any(graders.values()) else "graded"}
    for name, g in graders.items():
        ps = [i for i in g if items[i]["part"] == "passage"]
        human, judge = [g[i] for i in ps], [items[i]["judge"] for i in ps]
        ans = [i for i in g if items[i]["part"] == "answer"]
        auto = [i for i in ans if items[i]["auto_pass"]]
        out["graders"][name] = {
            "passages": {"graded": len(ps), "exact": _share(sum(a == b for a, b in zip(human, judge)), len(ps)),
                         "kappa": round(kappa(human, judge), 3) if ps else None,
                         "answers_question_agree": _share(sum((a == 2) == (b == 2) for a, b in zip(human, judge)), len(ps)),
                         "human_grades": dict(Counter(map(str, human)))},
            "answers": {"graded": len(ans), "acceptable": sum(g[i] for i in ans),
                        "rejected_items": sorted(i for i in ans if g[i] == 0),
                        "auto_passed_but_rejected": sorted(i for i in auto if g[i] == 0)},
        }
    if len(graders) >= 2:
        names = list(graders)
        a, b = graders[names[0]], graders[names[1]]
        both = [i for i in a if i in b and items[i]["part"] == "passage"]
        out["between_graders"] = {"graders": names[:2], "passages": len(both),
                                  "kappa": round(kappa([a[i] for i in both], [b[i] for i in both]), 3) if both else None}
    return out


def _share(k: int, n: int) -> float | None:
    return round(k / n, 3) if n else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Human review sheet and agreement")
    parser.add_argument("action", choices=["export", "score"])
    parser.add_argument("--force", action="store_true", help="replace an existing sheet (graders' files stop matching)")
    args = parser.parse_args(argv)
    if args.action == "export":
        sheet, key = export(force=args.force)
        print(f"wrote {sheet.relative_to(REPO_ROOT)} and {key.relative_to(REPO_ROOT)}")
        return 0
    result = score()
    (DIR / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
