"""Model thị giác đọc ảnh -> hóa đơn. Dùng lại reader/ (code đối chiếu phép cộng nằm trong đó)."""
import re
import time

from . import llm

_CTRL = re.compile(r"[\x00-\x1f\x7f<>]")
READS = 2  # số lần đọc độc lập (giảm để đỡ chạm giới hạn tốc độ của gói miễn phí)


def clean(s: str, n: int = 100) -> str:
    return _CTRL.sub(" ", s).strip()[:n] or "Món"


def _caller(model, system, images, text, schema):
    """Cầu nối cho reader.read: reader gọi (model, system, images, text, schema) -> (dict, usage)."""
    return llm.generate_json(text, schema, image=list(images), system=system), {"in": 0, "out": 0, "usd": 0.0}


def _key(res):
    r = res.receipt
    return tuple(sorted(i.line_total for i in r.items if i.line_total)), r.total


def read_receipt(data: bytes) -> dict:
    """Đọc READS lần, code so sánh. Trả hóa đơn dạng schemas/receipt.schema.json (+ ready, issues)."""
    from receipt.reader import read
    from receipt.team import from_result
    reads = []
    for n in range(READS):
        llm.log(f"đọc ảnh lần {n + 1}/{READS}: bắt đầu")
        t = time.time()
        try:
            res = read(data, mode="check", model="gemini", caller=_caller)
        except Exception as e:
            llm.log(f"đọc ảnh lần {n + 1}/{READS}: LỖI sau {time.time() - t:.1f}s: {str(e)[:120]}")
            if not reads and n == READS - 1:
                raise
            continue
        llm.log(f"đọc ảnh lần {n + 1}/{READS}: xong sau {time.time() - t:.1f}s, khớp phép cộng={res.consistent}")
        if res.receipt is not None:
            reads.append(res)
    if not reads:
        raise RuntimeError("Model không đọc được hóa đơn")
    good = [r for r in reads if r.consistent]
    if len(reads) == READS and len(good) == READS and len({_key(r) for r in good}) == 1:
        best, note = good[0], None
    elif len(good) == 1 and len(reads) == READS:
        best, note = good[0], None  # chỉ một bản qua phép cộng: code chọn bản đó
    elif len(reads) < READS and good:
        best, note = good[0], None  # một lần đọc lỗi tạm thời, bản còn lại khớp phép cộng
    else:
        best = (good or reads)[0]
        note = "Các lần đọc không thống nhất hoặc phép cộng không khớp, cần người dùng kiểm tra"
    team = from_result(best)
    if team is None:
        raise RuntimeError("Model không đọc được hóa đơn")
    if note:
        team["ready"] = False
        team["issues"] = list(team.get("issues") or []) + [note]
    for it in team["items"]:
        it["name"] = clean(it["name"])
    return team
