import base64

Image = tuple[bytes, str]  # (data, media type)


def content_blocks(images: list[Image], text: str) -> list[dict]:
    """Anthropic-style user content: images first, then the text."""
    blocks = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}}
        for data, media_type in images
    ]
    return blocks + [{"type": "text", "text": text}]
