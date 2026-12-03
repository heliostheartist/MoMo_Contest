"""Dịch vụ đọc hóa đơn + trang sửa.  uvicorn receipt.api:app --port 8100

POST /read     ảnh -> ReadResult + receipt_team (đúng schemas/receipt.schema.json; ready=True thì POST thẳng /api/receipts)
POST /check    Receipt JSON -> issues (code đối chiếu, dùng khi người dùng sửa số)
POST /confirm  lưu ảnh + bản đã xác nhận vào data/real/ (thành đáp án cho bộ đo ảnh thật)
GET  /         trang sửa hóa đơn
"""
import hashlib, json
from pathlib import Path
from fastapi import FastAPI, UploadFile, Form, HTTPException
from fastapi.responses import HTMLResponse
from starlette.concurrency import run_in_threadpool
from .reader import read
from .schema import Receipt, ReadResult
from .check import check, normalize, is_money_ok, uncertain
from . import llm
from .team import from_result
from . import rules
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
CACHE, REAL = ROOT / "runs" / "cache", ROOT / "data" / "real"
MAX_BYTES = 8 * 1024 * 1024
app = FastAPI(title="Đọc hóa đơn")


@app.post("/read")
async def read_ep(image: UploadFile, mode: str = Form("vote")):
    if mode not in ("single", "check", "agent", "vote"):
        raise HTTPException(400, "mode sai")
    data = await image.read()
    if not data or len(data) > MAX_BYTES:
        raise HTTPException(400, "Ảnh rỗng hoặc quá 8MB")
    h = hashlib.sha256(data).hexdigest()
    key = CACHE / f"{h}_{mode}_{llm.default_model().replace(':', '_')}.json"
    if key.exists():
        res = ReadResult(**json.loads(key.read_text(encoding="utf-8")))
        return dict(json.loads(res.model_dump_json()), receipt_team=from_result(res), sha256=h, cached=True)
    try:
        res = await run_in_threadpool(read, data, mode=mode)
    except Exception as e:
        raise HTTPException(502, f"Không đọc được ảnh: {e}")
    CACHE.mkdir(parents=True, exist_ok=True)
    key.write_text(res.model_dump_json(), encoding="utf-8")
    return dict(json.loads(res.model_dump_json()), receipt_team=from_result(res), sha256=h, cached=False)


class RulesIn(BaseModel):
    text: str
    items: list[dict] = []
    members: list[str] = []
    total: int = 0


@app.post("/rules")
async def rules_ep(body: RulesIn):
    """Lời mô tả cách chia (nói hoặc gõ) -> quy tắc chia đã kiểm tra."""
    if not body.text.strip() or len(body.text) > 2000:
        raise HTTPException(400, "Lời mô tả trống hoặc quá dài")
    try:
        return await run_in_threadpool(rules.parse, body.text, body.items, body.members, body.total)
    except Exception as e:
        raise HTTPException(502, f"Không hiểu được lời mô tả: {e}")


@app.post("/check")
def check_ep(r: Receipt):
    r = normalize(r)
    issues = check(r)
    lines, fields = uncertain(issues)
    return dict(receipt=r, issues=issues, uncertain_lines=lines, uncertain_fields=fields, consistent=is_money_ok(issues))


@app.post("/confirm")
async def confirm_ep(image: UploadFile, receipt: str = Form(...)):
    r = Receipt(**json.loads(receipt))
    data = await image.read()
    h = hashlib.sha256(data).hexdigest()[:16]
    REAL.mkdir(parents=True, exist_ok=True)
    (REAL / f"{h}.jpg").write_bytes(data)
    (REAL / f"{h}.json").write_text(r.model_dump_json(indent=1), encoding="utf-8")
    return {"saved": h}


@app.get("/", response_class=HTMLResponse)
def page():
    return (Path(__file__).parent / "edit.html").read_text(encoding="utf-8")
