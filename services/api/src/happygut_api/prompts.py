"""Load versioned runtime prompts from prompts/runtime/<id>/v<N>.md (front matter + body)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Prompt:
    id: str
    version: int
    model: str
    temperature: float
    body: str

    @property
    def ref(self) -> str:
        return f"{self.id}@v{self.version}"

    def _fill(self, text: str, values: dict[str, str]) -> str:
        # Only {name} placeholders are replaced, so JSON braces in values are safe.
        def sub(m: re.Match[str]) -> str:
            key = m.group(1)
            if key not in values:
                raise KeyError(f"{self.ref}: missing value for {{{key}}}")
            return str(values[key])

        return re.sub(r"\{([a-z_]+)\}", sub, text)

    def render(self, **values: str) -> str:
        """The whole prompt as one text (fixed rules and per-request data together)."""
        fixed, request = self.split()
        return self._fill(fixed if request is None else f"{fixed}\n\n{request}", values)

    def split(self) -> tuple[str, str | None]:
        """(fixed part, per-request part) of the body. The per-request part starts after a line
        "=== per request ... ===" and is None when the prompt has no such line."""
        m = _PER_REQUEST.search(self.body)
        if not m:
            return self.body, None
        return self.body[: m.start()].strip(), self.body[m.end():].strip()

    def parts(self, **values: str) -> tuple[str, str | None]:
        """(instructions, message). The instructions hold only what is the same for many requests (rules, and at most
        the diagnosis and language), so the provider's prompt cache can reuse them; the message holds this request's
        data. Each part needs only its own placeholders."""
        fixed, request = self.split()
        keys = set(re.findall(r"\{([a-z_]+)\}", fixed))
        instructions = self._fill(fixed, {k: v for k, v in values.items() if k in keys})
        return instructions, None if request is None else self._fill(request, values)


_PER_REQUEST = re.compile(r"^=== per request[^\n]*===[ \t]*$", re.M)


def load_prompt(prompts_dir: Path, prompt_id: str, version: int | None = None) -> Prompt:
    folder = prompts_dir / prompt_id
    versions = sorted(int(p.stem[1:]) for p in folder.glob("v*.md"))
    if not versions:
        raise FileNotFoundError(f"no versions for prompt {prompt_id} in {folder}")
    v = version if version is not None else versions[-1]
    text = (folder / f"v{v}.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError(f"{prompt_id} v{v}: missing front matter")
    meta = yaml.safe_load(m.group(1))
    if meta.get("id") != prompt_id or int(meta.get("version")) != v:
        raise ValueError(f"{prompt_id} v{v}: front matter id/version mismatch")
    return Prompt(prompt_id, v, str(meta.get("model", "")), float(meta.get("temperature", 0.0)), m.group(2).strip())
