import time

from ..config import settings
from . import anthropic_api, claude_cli
from .content import Image
from .pricing import cost_usd

PROVIDERS = {"anthropic": anthropic_api.complete, "claudecli": claude_cli.complete}


def default_model() -> str:
    return settings.model


def call(spec: str, system: str, images: list[Image], text: str, schema: dict, retries: int | None = None) -> tuple[dict, dict]:
    """Runs one structured completion for `spec` ("provider:model") and returns (data, usage).

    usage = {in, out, s (seconds), usd}. Failures are retried with a linear back-off.
    """
    provider, model = spec.split(":", 1)
    complete = PROVIDERS[provider]
    attempts = (settings.llm_retries if retries is None else retries) + 1
    for attempt in range(attempts):
        try:
            started = time.time()
            data, usage = complete(model, system, images, text, schema)
            usage.update(s=time.time() - started, usd=cost_usd(model, usage["in"], usage["out"]))
            return data, usage
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError("unreachable")
