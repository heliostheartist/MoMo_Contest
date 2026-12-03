"""Local Claude CLI as a provider. Development and benchmarking only; production uses the API."""
import json
import os
import shutil
import subprocess

from ..config import settings
from .content import Image, content_blocks

EMPTY_MCP_CONFIG = json.dumps({"mcpServers": {}})


def _binary() -> str:
    """On Windows the npm `.cmd` shim mangles quoted arguments, so run the bundled executable directly."""
    found = shutil.which("claude") or "claude"
    if found.lower().endswith(".cmd"):
        exe = os.path.join(os.path.dirname(found), "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
        if os.path.exists(exe):
            return exe
    return found


def complete(model: str, system: str, images: list[Image], text: str, schema: dict) -> tuple[dict, dict]:
    message = {"type": "user", "message": {"role": "user", "content": content_blocks(images, text)}}
    command = [
        _binary(), "-p", "--model", model,
        "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
        "--tools", "", "--no-session-persistence",
        "--strict-mcp-config", "--mcp-config", EMPTY_MCP_CONFIG, "--setting-sources", "", "--disable-slash-commands",
        "--system-prompt", system, "--json-schema", json.dumps(schema),
    ]
    process = subprocess.run(
        command, input=json.dumps(message, ensure_ascii=False) + "\n", capture_output=True,
        text=True, encoding="utf-8", timeout=settings.cli_timeout_s,
    )
    result = next((json.loads(line) for line in reversed(process.stdout.splitlines()) if '"type":"result"' in line), None)
    if not result or result.get("is_error"):
        raise RuntimeError(f"Claude CLI failed: {(result or {}).get('result') or process.stderr[-500:]}")
    usage = result.get("usage", {})
    tokens_in = sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    data = result.get("structured_output") or json.loads(result["result"])
    return data, {"in": tokens_in, "out": usage.get("output_tokens", 0)}
