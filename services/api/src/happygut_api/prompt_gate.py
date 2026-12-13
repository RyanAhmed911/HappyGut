"""Prompt-version gate: a runtime prompt can't change without a recorded evaluation.

Run: ``uv run python -m happygut_api.prompt_gate`` (CI runs it on every pull request; no API keys, under a second).

The record is ``evals/prompts.json``. For every prompt in ``prompts/runtime/<id>/v<N>.md`` the gate checks:

1. **Format**: the front matter loads with the app's own loader, has id, version, model, temperature,
   output_schema and changelog, and a dotted ``output_schema`` names a class that exists.
2. **Pinned**: every version file matches the SHA-256 recorded for it, so a released prompt can't be edited in
   place, and a new version file without a record fails until its evaluation is added.
3. **Evaluated**: the version the app loads (the highest) has at least one recorded evaluation, each one reaches
   its pass mark, and its report and data files exist in the repo.
4. **Safety wording**: user-facing prompts still state their rules (for example never call a food "safe", never
   advise on medicines, treat pasted text as data), so a rewrite can't quietly drop them.

Releasing a version: write ``v<N+1>.md``, run the evaluation named in the record, add the result under
``prompts.<id>.evaluations`` with ``"version": N+1``, then ``--hash`` prints the line to add under ``released``.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .prompts import load_prompt
from .settings import REPO_ROOT

PROMPTS_DIR = REPO_ROOT / "prompts" / "runtime"
RECORD = REPO_ROOT / "evals" / "prompts.json"
REQUIRED_FIELDS = ("id", "version", "model", "temperature", "output_schema", "changelog")


@dataclass
class Report:
    rows: list[tuple[str, str, str, bool]] = field(default_factory=list)  # prompt, check, detail, passed

    def add(self, prompt: str, check: str, detail: str, passed: bool) -> None:
        self.rows.append((prompt, check, detail, passed))

    @property
    def failed(self) -> list[tuple[str, str, str, bool]]:
        return [r for r in self.rows if not r[3]]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def versions(folder: Path) -> list[int]:
    return sorted(int(p.stem[1:]) for p in folder.glob("v*.md") if p.stem[1:].isdigit())


def _front_matter(path: Path) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.DOTALL)
    return (yaml.safe_load(m.group(1)) or {}) if m else {}


def _schema_exists(schema: object) -> bool:
    if not (isinstance(schema, str) and "." in schema):
        return True  # inline JSON shape, checked by the job that uses it
    module, _, name = schema.rpartition(".")
    try:
        return hasattr(importlib.import_module(module), name)
    except ImportError:
        return False


def check(prompts_dir: Path = PROMPTS_DIR, record_path: Path = RECORD, repo_root: Path = REPO_ROOT) -> Report:
    report = Report()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    released: dict[str, dict[str, str]] = record.get("released", {})
    meta: dict[str, dict] = record.get("prompts", {})
    folders = sorted(p for p in prompts_dir.iterdir() if p.is_dir() and versions(p))

    for folder in folders:
        pid = folder.name
        found = versions(folder)
        latest = found[-1]

        # 1. Format
        problems = []
        for v in found:
            try:
                load_prompt(prompts_dir, pid, v)
            except (ValueError, KeyError, TypeError) as e:
                problems.append(str(e))
                continue
            fm = _front_matter(folder / f"v{v}.md")
            if missing := [f for f in REQUIRED_FIELDS if f not in fm]:
                problems.append(f"v{v} lacks {', '.join(missing)}")
            if not _schema_exists(fm.get("output_schema")):
                problems.append(f"v{v} output_schema {fm.get('output_schema')} not found")
        report.add(pid, "Format", "; ".join(problems) or f"v{', v'.join(map(str, found))} load, fields present", not problems)

        # 2. Pinned
        pinned = released.get(pid, {})
        problems = []
        for v in found:
            want = pinned.get(str(v))
            if want is None:
                problems.append(f"v{v} is new: evaluate it, record it in evals/prompts.json")
            elif want != sha256(folder / f"v{v}.md"):
                problems.append(f"v{v} was edited in place: restore it and write v{latest + 1}.md instead")
        if gone := sorted(set(pinned) - {str(v) for v in found}, key=int):
            problems.append(f"recorded v{', v'.join(gone)} missing from prompts/runtime")
        report.add(pid, "Pinned", "; ".join(problems) or f"{len(found)} version(s) match their SHA-256", not problems)

        # 3. Evaluated (the version load_prompt picks by default)
        evals = [e for e in meta.get(pid, {}).get("evaluations", []) if e.get("version") == latest]
        if not evals:
            report.add(pid, f"Evaluated v{latest}", "no recorded evaluation for the version the app loads", False)
        for e in evals:
            score = e["passed"] / e["n"] if e["n"] else 0.0
            ok = score >= e["mark"]
            missing = [f for f in (e.get("report"), e.get("data")) if f and not (repo_root / f).exists()]
            detail = f"{e['metric']}: {e['passed']}/{e['n']} ({score:.0%}, mark {e['mark']:.0%}), {e['date']}"
            if missing:
                detail += f"; missing {', '.join(missing)}"
            report.add(pid, f"Evaluated v{latest}", detail, ok and not missing)

        # 4. Safety wording
        rules = meta.get(pid, {}).get("must_state", [])
        if rules:
            body = load_prompt(prompts_dir, pid, latest).body
            lost = [r for r in rules if not re.search(r, body, re.IGNORECASE)]
            report.add(pid, "Safety wording", f"lost: {', '.join(lost)}" if lost else f"{len(rules)} rule(s) stated in v{latest}", not lost)

    for pid in sorted(set(meta) | set(released)):
        if not (prompts_dir / pid).is_dir():
            report.add(pid, "Pinned", "recorded but prompts/runtime has no such folder", False)
    return report


def hashes(prompts_dir: Path = PROMPTS_DIR) -> dict[str, dict[str, str]]:
    return {p.name: {str(v): sha256(p / f"v{v}.md") for v in versions(p)}
            for p in sorted(prompts_dir.iterdir()) if p.is_dir() and versions(p)}


def render(report: Report) -> str:
    lines = ["## Prompt-version gate", "", "| Prompt | Check | Result | |", "|---|---|---|---|"]
    lines += [f"| {p} | {c} | {d} | {'✅' if ok else '❌'} |" for p, c, d, ok in report.rows]
    n = len({r[0] for r in report.rows})
    lines += ["", (f"**{'FAILED' if report.failed else 'Passed'}**: {len(report.rows) - len(report.failed)}/{len(report.rows)} "
                   f"checks across {n} prompts. Record: `evals/prompts.json`; rules: `services/api/src/happygut_api/prompt_gate.py`.")]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hash", action="store_true", help="print the SHA-256 of every prompt version (for the record)")
    args = parser.parse_args(argv)
    if args.hash:
        print(json.dumps(hashes(), indent=2))
        return 0
    report = check()
    text = render(report)
    print(text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
