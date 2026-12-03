import json

from ..config import settings
from .content import Image, content_blocks


def complete(model: str, system: str, images: list[Image], text: str, schema: dict) -> tuple[dict, dict]:
    import anthropic

    response = anthropic.Anthropic().messages.create(
        model=model,
        max_tokens=settings.max_output_tokens,
        system=system,
        output_config={"format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": content_blocks(images, text)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("The model refused the request")
    output = next(block.text for block in response.content if block.type == "text")
    return json.loads(output), {"in": response.usage.input_tokens, "out": response.usage.output_tokens}
