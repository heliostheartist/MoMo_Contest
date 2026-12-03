"""One transcription session: prompt and schema loading, the model call, usage accounting."""
from typing import Callable, Optional

from pydantic import ValidationError

from . import llm
from .imaging import EncodedImage
from .models import Receipt
from .repair import normalize
from .resources import prompt, schema

# (model, system prompt, images, user text, JSON schema) -> (data, usage); injectable for other providers and tests.
Caller = Callable[[str, str, list[EncodedImage], str, dict], tuple[dict, dict]]


def parse_extraction(data: dict) -> tuple[Optional[Receipt], Optional[str]]:
    try:
        return normalize(Receipt(**data)), None
    except ValidationError as error:
        return None, str(error)[:300]


class Session:
    """Accumulates token usage, cost and call count over every model call made for one receipt."""

    def __init__(self, model: str, caller: Optional[Caller] = None):
        self.model = model
        self.caller = caller or llm.call
        self.system = prompt("extract_receipt")
        self.schema = schema("receipt_extraction")
        self.usage = {"in": 0, "out": 0, "usd": 0.0, "calls": 0}
        self.trace: list[dict] = []

    def extract(self, images: list[EncodedImage], user_prompt: Optional[str] = None, model: Optional[str] = None) -> dict:
        data, usage = self.caller(model or self.model, self.system, images, user_prompt or prompt("extract_user"), self.schema)
        for key in ("in", "out", "usd"):
            self.usage[key] += usage[key]
        self.usage["calls"] += 1
        return data
