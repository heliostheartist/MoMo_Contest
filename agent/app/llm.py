"""Nơi duy nhất gọi Gemini (SDK google-genai). Key: GEMINI_API_KEY, model: GEMINI_MODEL."""
import io
import json
import os
import random
import sys
import time

RETRIES = 3  # tối đa 3 lần mỗi model, chờ ~2s rồi ~4s giữa các lần
MAX_IMG_BYTES = int(1.5 * 1024 * 1024)


def log(msg: str):
    """Log có giờ ra màn hình (stderr, không lẫn với đầu ra của test)."""
    print(time.strftime("%H:%M:%S ") + msg, file=sys.stderr, flush=True)


def timeout_s() -> float:
    return float(os.environ.get("GEMINI_TIMEOUT_S", "40"))


def shrink(data: bytes, mime: str) -> tuple[bytes, str]:
    """Ảnh > 1,5 MB thì thu nhỏ (JPEG, cạnh dài giảm dần) trước khi gửi."""
    if len(data) <= MAX_IMG_BYTES:
        return data, mime
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    side = 1600
    while True:
        c = im.copy()
        c.thumbnail((side, side))
        b = io.BytesIO()
        c.save(b, "JPEG", quality=85)
        if b.tell() <= MAX_IMG_BYTES or side <= 600:
            log(f"thu nhỏ ảnh {len(data)//1024}KB -> {b.tell()//1024}KB ({c.width}x{c.height})")
            return b.getvalue(), "image/jpeg"
        side = int(side * 0.75)


def model_name() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def gemini_schema(node):
    """Gemini response_schema không nhận additionalProperties và anyOf [X, null]: đổi sang nullable.
    Chỉ đổi dạng khai báo schema; đầu ra vẫn được code kiểm tra như cũ."""
    if isinstance(node, list):
        return [gemini_schema(x) for x in node]
    if not isinstance(node, dict):
        return node
    node = {k: gemini_schema(v) for k, v in node.items() if k != "additionalProperties"}
    any_of = node.get("anyOf")
    if any_of:
        non_null = [x for x in any_of if x.get("type") != "null"]
        if len(non_null) == 1 and len(any_of) == 2:
            node.pop("anyOf")
            node.update(non_null[0])
            node["nullable"] = True
    return node


RETRY_CODES = {429, 500, 502, 503, 504}
_STATUS = {"RESOURCE_EXHAUSTED", "INTERNAL", "BAD_GATEWAY", "UNAVAILABLE", "DEADLINE_EXCEEDED"}


def fallback_model() -> str | None:
    m = os.environ.get("GEMINI_FALLBACK_MODEL", "").strip()
    return m if m and m != model_name() else None


def _retryable(e: Exception) -> bool:
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    if isinstance(code, int):
        return code in RETRY_CODES
    import httpx
    if isinstance(e, (httpx.TimeoutException, httpx.TransportError)):
        return True
    # lỗi mạng tạm thời (không có mã HTTP) và mã trạng thái dạng chữ
    return getattr(e, "status", None) in _STATUS or isinstance(e, (ConnectionError, TimeoutError))


def _wait(k: int) -> float:
    """Chờ 2, 4, 8... giây cộng ngẫu nhiên 0-1 giây."""
    w = 2 ** (k + 1) + random.random()
    time.sleep(w)
    return w


def _call_with_retry(client, model, parts, cfg):
    for k in range(RETRIES):
        t = time.time()
        log(f"Gemini {model} lần {k + 1}/{RETRIES}: gửi")
        try:
            r = client.models.generate_content(model=model, contents=parts, config=cfg)
            if not r.text:
                raise RuntimeError("Gemini không trả nội dung (có thể bị chặn bởi bộ lọc an toàn)")
            out = json.loads(r.text)
            log(f"Gemini {model} lần {k + 1}/{RETRIES}: xong sau {time.time() - t:.1f}s")
            return out
        except Exception as e:
            code = getattr(e, "code", None) or type(e).__name__
            retry = k < RETRIES - 1 and _retryable(e)
            log(f"Gemini {model} lần {k + 1}/{RETRIES}: LỖI {code} sau {time.time() - t:.1f}s"
                + (f", {str(e)[:120]!r}" if not retry else ""))
            if not retry:
                raise
            w = _wait(k)
            log(f"  đã chờ {w:.1f}s, thử lại")


def generate_json(prompt: str, schema: dict, image=None, system: str | None = None) -> dict:
    """Gửi text (+ ảnh) và trả dict theo schema. image: (bytes, mime) hoặc danh sách các cặp đó.
    Lỗi tạm thời (429/5xx) thử lại tối đa RETRIES lần; vẫn lỗi thì thử model GEMINI_FALLBACK_MODEL (nếu có)."""
    from google import genai
    from google.genai import types
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Thiếu biến môi trường GEMINI_API_KEY")
    imgs = [] if image is None else (image if isinstance(image, list) else [image])
    imgs = [shrink(b, m) for b, m in imgs]
    parts = [types.Part.from_bytes(data=b, mime_type=m) for b, m in imgs] + [prompt]
    log(f"gửi {len(imgs)} ảnh {[len(b) // 1024 for b, _ in imgs]}KB, prompt {len(prompt)} ký tự")
    cfg = types.GenerateContentConfig(system_instruction=system, temperature=0,
                                      response_mime_type="application/json",
                                      response_schema=gemini_schema(schema))
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=int(timeout_s() * 1000)))
    try:
        return _call_with_retry(client, model_name(), parts, cfg)
    except Exception as e:
        fb = fallback_model()
        if fb is None or not _retryable(e):
            raise
        log(f"model chính hết lượt thử, chuyển sang model dự phòng {fb}")
        return _call_with_retry(client, fb, parts, cfg)
