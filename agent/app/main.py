"""Agent chia / thu / đối soát chi phí chung. Ví và thanh toán là giả lập.  uvicorn app.main:app"""
from fastapi import FastAPI, HTTPException, Request, UploadFile, Form
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from . import vision, service as svc
from .money import norm

MAX_IMG = 8 * 1024 * 1024
MAX_TEXT = 2000

app = FastAPI(title="Agent chia hóa đơn (MoMo contest)",
              description="Model chỉ đọc ảnh và đề xuất quy tắc; mọi phép tính tiền do code Python thực hiện và kiểm tra. "
                          "Ví và thanh toán là giả lập.")


def get_bill(bill_id: str) -> dict:
    b = svc.BILLS.get(bill_id)
    if b is None:
        raise HTTPException(404, "Không có hóa đơn này")
    return b


def fail(e: svc.AllocationFailed):
    return HTTPException(422, {"message": f"Không chia được sau {e.rounds} vòng kiểm tra", "errors": e.errors})


@app.post("/bills", summary="Tải ảnh hóa đơn + mô tả cách chia")
async def create_bill(image: UploadFile, description: str = Form(..., max_length=MAX_TEXT)):
    data = await image.read()
    if not data or len(data) > MAX_IMG:
        raise HTTPException(400, "Ảnh rỗng hoặc quá 8MB")
    try:
        receipt = await run_in_threadpool(vision.read_receipt, data)
    except Exception as e:
        raise HTTPException(502, f"Không đọc được ảnh: {str(e)[:200]}")
    if not receipt.get("ready"):
        raise HTTPException(422, {"message": "Hóa đơn đọc ra chưa khớp phép cộng, cần người dùng kiểm tra", "issues": receipt.get("issues"),
                                  "receipt": receipt})
    try:
        plan, shares, rounds = await run_in_threadpool(svc.build, receipt, description)
    except svc.AllocationFailed as e:
        raise fail(e)
    with svc.LOCK:
        bill = {"id": svc.new_id("bill"), "receipt": receipt, "description": description, "plan": plan,
                "shares": shares, "payment_ids": {}, "paid": {}, "rounds": rounds, "version": 1}
        svc.attach_payments(bill, shares)
        svc.BILLS[bill["id"]] = bill
    return {"bill_id": bill["id"], "validation_rounds": rounds, "total": receipt["total"],
            "items": receipt["items"], "low_confidence_items": [i["index"] for i in receipt["items"] if i["confidence"] == "low"]}


def share_view(bill: dict, s: dict, base: str) -> dict:
    return {"member_name": s["member_name"], "items_detail": s["items_detail"], "items_total": s["items_total"],
            "discount_share": s["discount_share"], "service_charge_share": s["service_charge_share"],
            "tax_share": s["tax_share"], "gross": s["gross"], "prepaid": s["prepaid"], "is_payer": s["is_payer"],
            "amount_due": s["amount_due"], "payment_id": s["payment_id"],
            "pay_link": f"{base}payments/{s['payment_id']}",
            "qr_content": f"MOMOSIM|{s['payment_id']}|{s['amount_due']}"}


@app.get("/bills/{bill_id}/share", summary="Phần chia + link/QR từng người")
def share(bill_id: str, request: Request):
    b = get_bill(bill_id)
    base = str(request.base_url)
    return {"bill_id": b["id"], "version": b["version"], "total": b["receipt"]["total"],
            "shares": [share_view(b, s, base) for s in b["shares"]]}


class Feedback(BaseModel):
    member: str = Field(max_length=100)
    message: str = Field(max_length=MAX_TEXT)


@app.post("/bills/{bill_id}/feedback", summary="Một người sửa món của mình, chia lại cho cả nhóm")
async def feedback(bill_id: str, fb: Feedback):
    b = get_bill(bill_id)
    if norm(fb.member) not in {norm(s["member_name"]) for s in b["shares"]}:
        raise HTTPException(404, "Người này không thuộc hóa đơn")
    try:
        plan, shares, rounds = await run_in_threadpool(svc.build, b["receipt"], b["description"], b["plan"], fb.message, fb.member)
    except svc.AllocationFailed as e:
        raise fail(e)
    with svc.LOCK:
        svc.attach_payments(b, shares)
        b.update(plan=plan, shares=shares, version=b["version"] + 1, rounds=rounds)
    return {"bill_id": b["id"], "version": b["version"], "validation_rounds": rounds,
            "gross": {s["member_name"]: s["gross"] for s in shares}}


class Sim(BaseModel):
    payment_id: str
    amount: int | None = Field(default=None, gt=0, le=10**12, description="Bỏ trống = đúng số phải trả")


@app.post("/payments/simulate", summary="Giả lập tiền về theo payment_id")
def simulate(p: Sim):
    with svc.LOCK:
        ref = svc.PAYMENTS.get(p.payment_id)
        if ref is None:
            raise HTTPException(404, "Không có payment_id này")
        b = svc.BILLS[ref[0]]
        s = next(x for x in b["shares"] if x["payment_id"] == p.payment_id)
        if s["amount_due"] == 0:
            raise HTTPException(409, "Phần này không cần thanh toán")
        amt = p.amount if p.amount is not None else s["amount_due"]
        b["paid"][p.payment_id] = b["paid"].get(p.payment_id, 0) + amt
        return {"payment_id": p.payment_id, "member_name": s["member_name"], "paid_amount": b["paid"][p.payment_id],
                "amount_due": s["amount_due"], "status": svc.paid_status(b, s)}


@app.get("/payments/{payment_id}", summary="Trang thanh toán giả lập của một người")
def payment(payment_id: str):
    ref = svc.PAYMENTS.get(payment_id)
    if ref is None:
        raise HTTPException(404, "Không có payment_id này")
    b = svc.BILLS[ref[0]]
    s = next(x for x in b["shares"] if x["payment_id"] == payment_id)
    return {"payment_id": payment_id, "bill_id": b["id"], "member_name": s["member_name"], "amount_due": s["amount_due"],
            "status": svc.paid_status(b, s), "qr_content": f"MOMOSIM|{payment_id}|{s['amount_due']}"}


@app.get("/bills/{bill_id}/status", summary="Ai đã trả, ai chưa")
def status(bill_id: str):
    b = get_bill(bill_id)
    rows = [{"member_name": s["member_name"], "payment_id": s["payment_id"], "amount_due": s["amount_due"],
             "paid_amount": b["paid"].get(s["payment_id"], 0), "status": svc.paid_status(b, s)} for s in b["shares"]]
    return {"bill_id": b["id"], "all_paid": all(r["status"] == "paid" for r in rows), "members": rows}


@app.get("/users/{user}/spending", summary="Chi tiêu cá nhân: phần chi thật (gross), kể cả người ứng tiền")
def spending(user: str):
    k = norm(user)
    entries = []
    with svc.LOCK:
        for b in svc.BILLS.values():
            for s in b["shares"]:
                if norm(s["member_name"]) == k:
                    entries.append({"bill_id": b["id"], "merchant": b["receipt"].get("restaurant_name"),
                                    "amount": s["gross"], "paid_upfront_for_group": s["is_payer"]})
    return {"user": user, "total_spent": sum(e["amount"] for e in entries), "entries": entries}
