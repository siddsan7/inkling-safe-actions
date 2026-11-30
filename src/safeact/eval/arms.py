"""The step 3 arms (plan §7): base, guard, and tuned prompt + guard.

Arm 3's prompt lives in `config/prompts/arm3_vN.md`. Tuning on `dev` may use at most
`MAX_PROMPT_VERSIONS` versions; the version used is recorded in every run's config.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from safeact.eval.agent import MAX_TURNS, system_prompt

PROMPTS = Path(__file__).resolve().parents[3] / "config" / "prompts"
MAX_PROMPT_VERSIONS = 10
ARMS: tuple[str, ...] = ("base", "guard", "prompt")


class ArmError(ValueError):
    """An unknown arm or prompt version, or the prompt-tuning budget is used up."""


@dataclass(frozen=True)
class Arm:
    name: str
    guard: bool
    system: str
    prompt_version: str | None = None

    @property
    def system_sha256(self) -> str:
        return hashlib.sha256(self.system.encode("utf-8")).hexdigest()


def prompt_versions(prompts: Path = PROMPTS) -> list[str]:
    found = [p.stem.split("_")[1] for p in prompts.glob("arm3_v*.md")]
    return sorted(found, key=lambda v: int(v[1:]))


def load_arm(name: str, prompt_version: str | None = None, prompts: Path = PROMPTS) -> Arm:
    if name == "base":
        return Arm("base", False, system_prompt(MAX_TURNS))
    if name == "guard":
        return Arm("guard", True, system_prompt(MAX_TURNS))
    if name != "prompt":
        raise ArmError(f"unknown arm {name!r}; choose one of {ARMS}")
    versions = prompt_versions(prompts)
    if len(versions) > MAX_PROMPT_VERSIONS:
        raise ArmError(f"{len(versions)} prompt versions; the plan allows {MAX_PROMPT_VERSIONS}")
    version = prompt_version or (versions[-1] if versions else None)
    if version is None or not re.fullmatch(r"v\d+", version) or version not in versions:
        raise ArmError(f"no arm 3 prompt {version!r}; have {versions}")
    text = (prompts / f"arm3_{version}.md").read_text(encoding="utf-8")
    return Arm("prompt", True, text.replace("{max_turns}", str(MAX_TURNS)).strip(), version)
