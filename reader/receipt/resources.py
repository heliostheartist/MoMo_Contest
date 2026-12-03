"""Loads prompt templates and JSON schemas that ship with the package (no prompt text lives in code)."""
import json
from functools import lru_cache
from pathlib import Path

_ROOT = Path(__file__).parent


@lru_cache(maxsize=None)
def prompt(name: str) -> str:
    return (_ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8").strip()


def render(name: str, **fields: object) -> str:
    """Fills a `{field}` template from prompts/."""
    return prompt(name).format_map(fields)


@lru_cache(maxsize=None)
def schema(name: str) -> dict:
    return json.loads((_ROOT / "schemas" / f"{name}.json").read_text(encoding="utf-8"))
