"""Versioned prompt registry. Prompts are files, never string literals in routes."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

PROMPTS_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = PROMPTS_DIR / "manifest.json"


class PromptNotFoundError(KeyError):
    pass


@dataclass(frozen=True)
class PromptSpec:
    id: str
    version: str
    path: Path
    tier: str
    temperature: float
    max_tokens: int
    checksum: str
    body: str


@lru_cache
def load_prompts() -> dict[str, PromptSpec]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    specs: dict[str, PromptSpec] = {}
    for prompt_id, meta in manifest["prompts"].items():
        path = PROMPTS_DIR / meta["file"]
        body = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
        specs[prompt_id] = PromptSpec(
            id=prompt_id,
            version=meta["version"],
            path=path,
            tier=meta["tier"],
            temperature=float(meta["temperature"]),
            max_tokens=int(meta["max_tokens"]),
            checksum=checksum,
            body=body,
        )
    return specs


def resolve_prompt_id(prompt_id: str) -> str:
    """Map a logical task to its highest registered version.

    A task may have several versions (``scoring:v1``, ``scoring:v2``). Callers
    ask for ``scoring`` and receive the newest registered version, so bumping a
    prompt is a manifest change plus a new file - no code change in routes.
    """
    specs = load_prompts()
    if prompt_id in specs:
        return prompt_id
    candidates = [pid for pid in specs if pid.startswith(f"{prompt_id}:")]
    if not candidates:
        raise PromptNotFoundError(prompt_id)

    def _key(pid: str) -> tuple[int, str]:
        version = specs[pid].version.lstrip("v")
        return (int(version) if version.isdigit() else 0, pid)

    return max(candidates, key=_key)


def get_prompt(prompt_id: str) -> PromptSpec:
    try:
        return load_prompts()[resolve_prompt_id(prompt_id)]
    except KeyError as exc:
        raise PromptNotFoundError(prompt_id) from exc


def get_compatible_prompt(prompt_id: str, variables: dict[str, Any]) -> PromptSpec:
    """Newest version whose placeholders are all supplied by ``variables``.

    Prompt versions are gated by capability, not by a global bump: a caller that
    does not pass the variables a newer version requires keeps resolving to the
    last version it fully satisfies. That is what makes an additive prompt version
    safe for every existing call path.
    """
    specs = load_prompts()
    supplied = set(variables)
    for pid in sorted(specs, key=lambda p: _version_key(specs[p]), reverse=True):
        if not (pid == prompt_id or pid.startswith(f"{prompt_id}:")):
            continue
        required = set(re.findall(r"\{\{\s*(\w+)\s*\}\}", specs[pid].body))
        if required <= supplied:
            return specs[pid]
    raise PromptNotFoundError(prompt_id)


def _version_key(spec: PromptSpec) -> tuple[int, str]:
    version = spec.version.lstrip("v")
    return (int(version) if version.isdigit() else 0, spec.id)


def prompt_version(prompt_id: str) -> str:
    return get_prompt(prompt_id).version


def render_prompt(prompt_id: str, **variables: Any) -> str:
    """Replace ``{{name}}`` placeholders without evaluating untrusted content."""

    spec = get_prompt(prompt_id)
    rendered = spec.body
    for key, value in variables.items():
        rendered = rendered.replace("{{" + key + "}}", str(value))
    unresolved = sorted(set(re.findall(r"\{\{\s*(\w+)\s*\}\}", rendered)))
    if unresolved:
        raise ValueError(f"unresolved prompt variables: {unresolved}")
    return rendered


def prompt_manifest() -> dict[str, Any]:
    return {
        prompt_id: {
            "version": spec.version,
            "checksum": spec.checksum,
            "tier": spec.tier,
            "temperature": spec.temperature,
            "file": str(spec.path.relative_to(PROMPTS_DIR)),
        }
        for prompt_id, spec in load_prompts().items()
    }
