"""Runtime settings. Every tunable threshold lives here; only the model spec is read from the environment."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # "provider:model", provider is `anthropic` (API key) or `claudecli` (local Claude CLI, development only).
    model: str = "anthropic:claude-haiku-5-5"

    # Image handling
    max_image_side_px: int = 1600
    max_upload_bytes: int = 8 * 1024 * 1024
    jpeg_quality: int = 90

    # LLM transport
    llm_retries: int = 2
    cli_timeout_s: int = 300
    max_output_tokens: int = 16000

    # Independent reads before a third tie-break read
    vote_reads: int = 2

    # Verification tolerances (dong)
    weighed_line_tolerance: int = 500
    rounding_tolerance: int = 500
    percent_tolerance_abs: int = 1000
    percent_tolerance_rel: float = 0.02

    # Split-rule input limit (characters)
    max_rules_chars: int = 2000

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(model=os.environ.get("RECEIPT_MODEL", cls.model))


settings = Settings.from_env()
