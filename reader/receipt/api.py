"""HTTP service.  uvicorn receipt.api:app --port 8100

POST /read     photo -> ReadResult + receipt_team (matches schemas/receipt.schema.json; ready=true can go straight to /api/receipts)
POST /rules    split description -> validated split rules
POST /check    Receipt JSON -> verification issues (used when the user edits numbers)
POST /confirm  stores the photo and the user-confirmed receipt under data/real/ (ground truth for the real-photo benchmark)
GET  /         receipt edit page
"""
import json
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from . import llm, rules
from .cache import ResultCache
from .check import check, is_money_ok, uncertain
from .config import settings
from .models import ReadResult, Receipt
from .reader import Mode, read
from .repair import normalize
from .team import from_result

ROOT = Path(__file__).resolve().parents[1]
CACHE = ResultCache(ROOT / "runs" / "cache")
CONFIRMED_DIR = ROOT / "data" / "real"

app = FastAPI(title="Receipt reader")


def _response(result: ReadResult, image_hash: str, cached: bool) -> dict:
    return {**json.loads(result.model_dump_json()), "receipt_team": from_result(result), "sha256": image_hash, "cached": cached}


@app.post("/read")
async def read_receipt(image: UploadFile, mode: Mode = Form(Mode.VOTE)):
    data = await image.read()
    if not data or len(data) > settings.max_upload_bytes:
        raise HTTPException(400, "Ảnh rỗng hoặc quá 8MB")
    image_hash = CACHE.image_hash(data)
    model = llm.default_model()
    if (cached := CACHE.get(image_hash, mode.value, model)) is not None:
        return _response(cached, image_hash, cached=True)
    try:
        result = await run_in_threadpool(read, data, mode=mode)
    except Exception as error:
        raise HTTPException(502, f"Không đọc được ảnh: {error}")
    CACHE.put(image_hash, mode.value, model, result)
    return _response(result, image_hash, cached=False)


class RulesRequest(BaseModel):
    text: str
    items: list[dict] = []
    members: list[str] = []
    total: int = 0


@app.post("/rules")
async def parse_split_rules(body: RulesRequest):
    if not body.text.strip() or len(body.text) > settings.max_rules_chars:
        raise HTTPException(400, "Lời mô tả trống hoặc quá dài")
    try:
        return await run_in_threadpool(rules.parse, body.text, body.items, body.members, body.total)
    except Exception as error:
        raise HTTPException(502, f"Không hiểu được lời mô tả: {error}")


@app.post("/check")
def check_receipt(receipt: Receipt):
    receipt = normalize(receipt)
    issues = check(receipt)
    lines, fields = uncertain(issues)
    return dict(receipt=receipt, issues=issues, uncertain_lines=lines, uncertain_fields=fields, consistent=is_money_ok(issues))


@app.post("/confirm")
async def confirm_receipt(image: UploadFile, receipt: str = Form(...)):
    confirmed = Receipt(**json.loads(receipt))
    data = await image.read()
    name = CACHE.image_hash(data)[:16]
    CONFIRMED_DIR.mkdir(parents=True, exist_ok=True)
    (CONFIRMED_DIR / f"{name}.jpg").write_bytes(data)
    (CONFIRMED_DIR / f"{name}.json").write_text(confirmed.model_dump_json(indent=1), encoding="utf-8")
    return {"saved": name}


@app.get("/", response_class=HTMLResponse)
def edit_page():
    return (Path(__file__).parent / "edit.html").read_text(encoding="utf-8")
