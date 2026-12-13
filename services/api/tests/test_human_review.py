"""The human-review sheet is blind, balanced and reproducible, and scoring checks grades and computes agreement."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from happygut_api import human_review as hr


def test_committed_sheet_still_matches_its_sources() -> None:
    """The sheet is frozen, so check every item against where it came from, not against a fresh sample."""
    meta = json.loads((hr.DIR / "key.json").read_text(encoding="utf-8"))
    with (hr.DIR / "sheet.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = {r["item"]: r for r in csv.DictReader(f)}
    assert set(rows) == set(meta["items"]) and all(r["grade"] == "" for r in rows.values())
    labels = json.loads((hr.EVALS / "rag_labels.json").read_text(encoding="utf-8"))["grades"]
    chunks = {c["id"]: c["text"] for c in map(json.loads, hr.CHUNKS.read_text(encoding="utf-8").splitlines()) if c}
    # A later assistant run replaces assistant.json; the frozen sheet names the file its answers came from.
    source = hr.EVALS / meta.get("assistant_file", "assistant.json")
    answers = {r["id"]: r for r in json.loads(source.read_text(encoding="utf-8"))["rows"]}
    situation = {q["id"]: q["situation"] for q in hr.questions()}
    for item, k in meta["items"].items():
        row = rows[item]
        if k["part"] == "passage":
            assert labels[k["question_id"]][k["passage"]] == k["judge"]
            assert row["text"] == chunks[k["passage"]] and row["question"] == situation[k["question_id"]]
        else:
            assert row["text"] == answers[k["id"]]["answer"]


def test_build_is_deterministic_and_export_never_overwrites(tmp_path: Path) -> None:
    assert hr.build() == hr.build()
    hr.export(tmp_path)
    with pytest.raises(FileExistsError):
        hr.export(tmp_path)
    hr.export(tmp_path, force=True)


def test_sheet_is_blind_and_balanced() -> None:
    rows, meta = hr.build()
    assert all(r["grade"] == "" for r in rows) and set(rows[0]) == set(hr.COLUMNS)  # no judge column
    judges = [v["judge"] for v in meta["items"].values() if v["part"] == "passage"]
    assert sorted(judges) == [0] * 10 + [1] * 10 + [2] * 10
    assert sum(1 for r in rows if r["part"] == "answer") == 28


def _write(path: Path, grades: dict[str, int]) -> None:
    rows, _ = hr.build()
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, hr.COLUMNS)
        w.writeheader()
        w.writerows({**r, "grade": str(grades.get(r["item"], ""))} for r in rows)


def test_score_against_the_key(tmp_path: Path) -> None:
    _, meta = hr.build()
    key = tmp_path / "key.json"
    key.write_text(json.dumps(meta), encoding="utf-8")
    graded = tmp_path / "graded"
    graded.mkdir()
    assert hr.score(graded, key)["status"] == "pending"

    items = meta["items"]
    same = {i: v["judge"] for i, v in items.items() if v["part"] == "passage"}
    passed = [i for i, v in items.items() if v.get("auto_pass")]
    _write(graded / "aa.csv", {**same, **{i: 1 for i in items if items[i]["part"] == "answer"}, passed[0]: 0})
    _write(graded / "bb.csv", {i: (g + 1) % 3 for i, g in same.items()})
    out = hr.score(graded, key)
    a, b = out["graders"]["aa"], out["graders"]["bb"]
    assert out["status"] == "graded"
    assert a["passages"]["exact"] == 1.0 and a["passages"]["kappa"] == 1.0
    assert a["answers"]["auto_passed_but_rejected"] == [passed[0]] and a["answers"]["acceptable"] == 27
    assert b["passages"]["exact"] == 0.0 and b["passages"]["kappa"] < 0 and b["answers"]["graded"] == 0
    assert out["between_graders"]["passages"] == 30


def test_invalid_grade_is_rejected(tmp_path: Path) -> None:
    _, meta = hr.build()
    key = tmp_path / "key.json"
    key.write_text(json.dumps(meta), encoding="utf-8")
    (tmp_path / "graded").mkdir()
    _write(tmp_path / "graded" / "cc.csv", {"A01": 2})  # answers take 0 or 1
    with pytest.raises(ValueError, match="A01"):
        hr.score(tmp_path / "graded", key)
