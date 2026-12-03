"""Chuyển kết quả đọc sang schemas/receipt.schema.json của nhóm (phần ghi được, không có id/created_at).

Backend (validate.js) đòi: quantity nguyên >= 1, ít nhất 1 món, subtotal = tổng amount,
total = subtotal - discount + service_charge + tax. Bill chưa khớp trả ready=False để người dùng sửa trước.
"""
from .schema import ReadResult, Receipt
from .check import check, is_money_ok, uncertain


def _vnd(v):
    return f"{v:,}".replace(",", ".")


def to_team(r: Receipt, issues=None) -> dict:
    issues = check(r) if issues is None else issues
    unsure, _ = uncertain(issues)
    why = {}
    for i in issues:
        for k in i.lines:
            why.setdefault(k, []).append(i.message)

    items = []
    for k, it in enumerate(r.items):
        note = None
        q, up = it.qty, it.unit_price
        if not float(q).is_integer() or q < 1 or up is None:  # hàng cân ký / không in đơn giá
            if up is not None:
                note = f"{f'{q:g}'.replace('.', ',')} x {_vnd(up)}"
            q, up = 1, it.line_total
        elif round(q) * up != it.line_total:
            note = f"In {round(q)} x {_vnd(up)} nhưng thành tiền {_vnd(it.line_total)}"
        if k in why:
            note = "; ".join(filter(None, [note] + why[k]))
        items.append(dict(index=k + 1, name=it.name.strip() or f"Dòng {k + 1}", quantity=int(round(q)),
                          unit_price=max(0, up), amount=max(0, it.line_total),
                          confidence="low" if k in unsure else "high", note=note))
    if not items:  # phiếu cà thẻ: không có món, chỉ có tổng
        items = [dict(index=1, name="Tổng hóa đơn (không có danh sách món)", quantity=1, unit_price=r.total,
                      amount=r.total, confidence="low", note="Hóa đơn không in món; cần người dùng xác nhận tổng")]

    sub = sum(i["amount"] for i in items)
    # Schema chung chỉ có discount / service_charge / tax: "khác" (làm tròn, phụ thu) gộp theo dấu
    disc = -sum(a.amount for a in r.adjustments if a.kind == "discount" or (a.kind == "other" and a.amount < 0))
    svc = sum(a.amount for a in r.adjustments if a.kind == "service" or (a.kind == "other" and a.amount > 0))
    tax = sum(a.amount for a in r.adjustments if a.kind == "tax")
    gap = r.total - (sub - disc + svc + tax)  # phần làm tròn còn lại (lỗi nhẹ ROUNDING)
    if gap < 0:
        disc -= gap
    elif gap > 0:
        svc += gap
    ready = is_money_ok(issues) and r.items != [] and disc <= sub and min(disc, svc, tax) >= 0
    return dict(
        restaurant_name=r.merchant,
        currency="VND",
        items=items,
        subtotal=sub,
        discount=disc or None,
        service_charge=svc or None,
        tax=tax or None,
        total=sub - max(disc, 0) + max(svc, 0) + max(tax, 0) if ready else r.total,
        total_printed=r.total,
        ready=ready,  # True: gửi thẳng POST /api/receipts; False: mở trang sửa, hỏi các dòng confidence=low
        issues=[i.message for i in issues],
    )


def from_result(res: ReadResult) -> dict | None:
    return to_team(res.receipt, res.issues) if res.receipt is not None else None
