"""Gọi model thị giác, trả (dict JSON, usage). spec = "provider:model".

anthropic:claude-haiku-5-5  -> API key (bản chạy thật, mặc định)
claudecli:claude-haiku-5-5  -> dùng Claude CLI trên máy (chỉ để phát triển/đo)
"""
import base64, json, os, shutil, subprocess, time

PRICE = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0)}  # USD / 1M token


def _blocks(images, text):
    return [{"type": "image", "source": {"type": "base64", "media_type": m, "data": base64.b64encode(b).decode()}}
            for b, m in images] + [{"type": "text", "text": text}]


def _claude_bin():
    # Trên Windows, shim .CMD làm hỏng tham số có dấu ngoặc kép/xuống dòng -> gọi thẳng claude.exe
    w = shutil.which("claude") or "claude"
    if w.lower().endswith(".cmd"):
        exe = os.path.join(os.path.dirname(w), "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
        if os.path.exists(exe):
            return exe
    return w


def _claudecli(model, system, images, text, schema):
    msg = {"type": "user", "message": {"role": "user", "content": _blocks(images, text)}}
    cmd = [_claude_bin(), "-p", "--model", model, "--input-format", "stream-json",
           "--output-format", "stream-json", "--verbose", "--tools", "", "--no-session-persistence",
           "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
           "--disable-slash-commands", "--system-prompt", system, "--json-schema", json.dumps(schema)]
    p = subprocess.run(cmd, input=json.dumps(msg, ensure_ascii=False) + "\n", capture_output=True,
                       text=True, encoding="utf-8", timeout=300)
    res = next((json.loads(l) for l in reversed(p.stdout.splitlines()) if '"type":"result"' in l), None)
    if not res or res.get("is_error"):
        raise RuntimeError(f"claude cli lỗi: {(res or {}).get('result') or p.stderr[-500:]}")
    u = res.get("usage", {})
    tin = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
    data = res.get("structured_output") or json.loads(res["result"])
    return data, {"in": tin, "out": u.get("output_tokens", 0)}


def _anthropic(model, system, images, text, schema):
    import anthropic
    r = anthropic.Anthropic().messages.create(
        model=model, max_tokens=16000, system=system,
        output_config={"format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": _blocks(images, text)}])
    if r.stop_reason == "refusal":
        raise RuntimeError("model từ chối")
    out = next(b.text for b in r.content if b.type == "text")
    return json.loads(out), {"in": r.usage.input_tokens, "out": r.usage.output_tokens}


def call(spec, system, images, text, schema, retries=2):
    prov, model = spec.split(":", 1)
    fn = {"claudecli": _claudecli, "anthropic": _anthropic}[prov]
    for k in range(retries + 1):
        try:
            t = time.time()
            data, u = fn(model, system, images, text, schema)
            pi, po = PRICE.get(model, (0, 0))
            u.update(s=time.time() - t, usd=(u["in"] * pi + u["out"] * po) / 1e6)
            return data, u
        except Exception:
            if k == retries:
                raise
            time.sleep(2 * (k + 1))


def default_model():
    return os.environ.get("RECEIPT_MODEL", "anthropic:claude-haiku-5-5")
