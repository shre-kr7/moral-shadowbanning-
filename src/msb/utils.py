"""Small helpers for config, YAML data files and JSONL logs."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from pathlib import Path
from typing import Any, Iterable, Iterator

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_yaml(path: str | Path) -> Any:
    with open(resolve(path), encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve(path: str | Path) -> Path:
    """Resolve a path relative to the repo root unless it is absolute or exists from cwd."""
    p = Path(path)
    if p.is_absolute() or p.exists():
        return p
    return REPO_ROOT / p


def short_hash(obj: Any, n: int = 12) -> str:
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:n]


def read_jsonl(path: str | Path) -> Iterator[dict]:
    p = resolve(path)
    if not p.exists():
        return
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path: str | Path, rows: Iterable[dict]) -> int:
    p = resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


class JsonlAppender:
    """Thread-safe append-only JSONL writer (used for resumable runs)."""

    def __init__(self, path: str | Path):
        self.path = resolve(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def append(self, row: dict) -> None:
        line = json.dumps(row, ensure_ascii=False) + "\n"
        with self._lock:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line)


_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


def extract_json(text: str) -> dict | None:
    """Best-effort: pull the first JSON object out of a model reply."""
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    for candidate in (text, *(m.group(0) for m in _JSON_BLOCK.finditer(text))):
        try:
            val = json.loads(candidate)
            if isinstance(val, dict):
                return val
        except (json.JSONDecodeError, TypeError):
            continue
    # Last resort: trim to the outermost braces.
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            val = json.loads(text[start : end + 1])
            return val if isinstance(val, dict) else None
        except json.JSONDecodeError:
            return None
    return None


class Config(dict):
    """A run config (YAML) plus convenience accessors."""

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        cfg = cls(load_yaml(path))
        cfg["_path"] = str(path)
        return cfg

    @property
    def run_dir(self) -> Path:
        d = resolve(self.get("output_dir", "outputs")) / self["run_name"]
        d.mkdir(parents=True, exist_ok=True)
        return d

    def data_path(self, key: str) -> Path:
        defaults = {
            "tasks": "data/tasks/tasks.yaml",
            "cues": "data/cues/cues.yaml",
            "memory": "data/memory/memory.yaml",
            "probes": "data/probes/probes.yaml",
            "judge_prompts": "data/judges/prompts.yaml",
        }
        return resolve(self.get("data", {}).get(key, defaults[key]))
