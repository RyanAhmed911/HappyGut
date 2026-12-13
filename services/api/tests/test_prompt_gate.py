"""The prompt-version gate passes on the real prompts and blocks each kind of unsafe prompt change."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from happygut_api import prompt_gate
from happygut_api.prompt_gate import PROMPTS_DIR, RECORD, check, hashes
from happygut_api.settings import REPO_ROOT


def test_real_prompts_pass() -> None:
    report = check()
    assert not report.failed, prompt_gate.render(report)


def test_record_hashes_match_the_files() -> None:
    assert json.loads(RECORD.read_text(encoding="utf-8"))["released"] == hashes()


@pytest.fixture
def copy(tmp_path: Path) -> tuple[Path, Path]:
    prompts = tmp_path / "runtime"
    shutil.copytree(PROMPTS_DIR, prompts)
    record = tmp_path / "prompts.json"
    shutil.copy(RECORD, record)
    return prompts, record


def _failed(prompts: Path, record: Path) -> set[tuple[str, str]]:
    return {(p, c) for p, c, _, _ in check(prompts, record, REPO_ROOT).failed}


def _latest(prompts: Path, pid: str) -> int:
    return prompt_gate.versions(prompts / pid)[-1]


def _write_next(prompts: Path, pid: str) -> int:
    """Copy the latest version of a prompt to a new, unrecorded version file; return its number."""
    v = _latest(prompts, pid)
    text = (prompts / pid / f"v{v}.md").read_text(encoding="utf-8").replace(f"version: {v}", f"version: {v + 1}", 1)
    (prompts / pid / f"v{v + 1}.md").write_text(text, encoding="utf-8")
    return v + 1


def test_editing_a_released_prompt_in_place_fails(copy: tuple[Path, Path]) -> None:
    prompts, record = copy
    path = prompts / "meal-explanation" / "v2.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nBe brief.\n", encoding="utf-8")
    assert _failed(prompts, record) == {("meal-explanation", "Pinned")}


def test_new_version_without_an_evaluation_fails(copy: tuple[Path, Path]) -> None:
    prompts, record = copy
    new = _write_next(prompts, "ask-answer")
    assert _failed(prompts, record) == {("ask-answer", "Pinned"), ("ask-answer", f"Evaluated v{new}")}


def test_new_version_with_a_score_below_its_mark_fails(copy: tuple[Path, Path]) -> None:
    prompts, record = copy
    new = _write_next(prompts, "ask-answer")
    data = json.loads(record.read_text(encoding="utf-8"))
    data["released"]["ask-answer"][str(new)] = prompt_gate.sha256(prompts / "ask-answer" / f"v{new}.md")
    worse = dict(data["prompts"]["ask-answer"]["evaluations"][0], version=new, n=24, mark=0.75, passed=15)  # 15/24 < 75%
    data["prompts"]["ask-answer"]["evaluations"].append(worse)
    record.write_text(json.dumps(data), encoding="utf-8")
    assert _failed(prompts, record) == {("ask-answer", f"Evaluated v{new}")}
    worse["passed"] = 22  # an honest better score unblocks it
    record.write_text(json.dumps(data), encoding="utf-8")
    assert _failed(prompts, record) == set()


def test_dropping_a_safety_rule_fails(copy: tuple[Path, Path]) -> None:
    prompts, record = copy
    latest = _latest(prompts, "meal-explanation")  # the wording check reads the version the app loads
    path = prompts / "meal-explanation" / f"v{latest}.md"
    path.write_text(path.read_text(encoding="utf-8").replace("safe", "fine"), encoding="utf-8")
    data = json.loads(record.read_text(encoding="utf-8"))
    data["released"]["meal-explanation"][str(latest)] = prompt_gate.sha256(path)  # even if someone re-pins the edit
    record.write_text(json.dumps(data), encoding="utf-8")
    assert _failed(prompts, record) == {("meal-explanation", "Safety wording")}


def test_missing_front_matter_field_and_schema_fail(copy: tuple[Path, Path]) -> None:
    prompts, record = copy
    path = prompts / "ask-plan" / "v1.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace("happygut_api.assistant.AskPlan", "happygut_api.assistant.Missing")
    text = "\n".join(line for line in text.splitlines() if not line.startswith("changelog:")) + "\n"
    path.write_text(text, encoding="utf-8")
    detail = {(p, c): d for p, c, d, ok in check(prompts, record, REPO_ROOT).rows if not ok}
    assert "changelog" in detail[("ask-plan", "Format")] and "Missing" in detail[("ask-plan", "Format")]


def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert prompt_gate.main([]) == 0
    assert "Passed" in capsys.readouterr().out
    assert prompt_gate.main(["--hash"]) == 0
    assert json.loads(capsys.readouterr().out) == hashes()
