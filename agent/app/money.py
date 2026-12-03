"""Mọi phép tính tiền nằm ở đây (số nguyên VND, không float). Model không tính tiền."""
import unicodedata
from typing import Literal, Optional
from pydantic import BaseModel, Field

MAX_AMOUNT = 10**12


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip().casefold()


class Share(BaseModel):
    member_name: str
    quantity: Optional[int] = None
    amount: Optional[int] = None


class Rule(BaseModel):
    item_index: int
    type: Literal["equal", "by_person", "exact", "exclude"]
    shares: list[Share] = []


class Member(BaseModel):
    name: str
    prepaid: int = 0


class Plan(BaseModel):
    payer: str
    members: list[Member] = Field(min_length=2)
    extra_charges_split: Literal["proportional", "equal"] = "proportional"
    rules: list[Rule]


def largest_remainder(total: int, weights: list[tuple[str, int]]) -> list[int]:
    """Chia `total` theo trọng số: lấy phần nguyên xuống, đồng dư cho phần dư lớn nhất, hòa thì khóa tên tăng dần."""
    if total < 0:
        raise ValueError("Khoản tiền âm")
    s = sum(w for _, w in weights)
    if s == 0:
        if total == 0:
            return [0] * len(weights)
        raise ValueError("Không có trọng số để phân bổ khoản tiền")
    base = [total * w // s for _, w in weights]
    rem = [total * w % s for _, w in weights]
    left = total - sum(base)
    order = sorted(range(len(weights)), key=lambda i: (-rem[i], norm(weights[i][0]), i))
    for i in order[:left]:
        base[i] += 1
    return base


def check_receipt(r: dict) -> list[str]:
    errs = []
    items = r.get("items") or []
    if not items:
        return ["Hóa đơn không có món"]
    idx = [i["index"] for i in items]
    if len(set(idx)) != len(idx):
        errs.append("Hóa đơn có index món bị lặp")
    for i in items:
        if not (0 <= i["amount"] <= MAX_AMOUNT):
            errs.append(f"Số tiền món {i['index']} không hợp lệ")
    sub = sum(i["amount"] for i in items)
    expect = sub - (r.get("discount") or 0) + (r.get("service_charge") or 0) + (r.get("tax") or 0)
    if expect != r["total"]:
        errs.append(f"Hóa đơn không khớp: món {sub} - giảm + phí + thuế = {expect}, tổng in {r['total']}")
    return errs


def compute(receipt: dict, plan: Plan) -> tuple[Optional[list[dict]], list[str]]:
    """Trả (shares, lỗi). Có lỗi thì shares là None. Lỗi viết cụ thể để gửi lại cho model sửa."""
    errs = check_receipt(receipt)
    if errs:
        return None, errs
    names = [m.name.strip() for m in plan.members]
    keys = [norm(n) for n in names]
    if any(not n for n in names) or len(set(keys)) != len(keys):
        errs.append("Tên thành viên rỗng hoặc trùng nhau")
        return None, errs
    pos = {k: i for i, k in enumerate(keys)}
    if norm(plan.payer) not in pos:
        errs.append(f"Người ứng tiền '{plan.payer}' không nằm trong danh sách thành viên")
    for m in plan.members:
        if not (0 <= m.prepaid <= MAX_AMOUNT):
            errs.append(f"Tiền ứng trước của {m.name} không hợp lệ")
    items = {i["index"]: i for i in receipt["items"]}
    seen = {}
    for r in plan.rules:
        if r.item_index not in items:
            errs.append(f"Quy tắc tham chiếu món {r.item_index} không có trên hóa đơn")
        elif r.item_index in seen:
            errs.append(f"Món {r.item_index} có hơn một quy tắc (bị tính hai lần)")
        seen[r.item_index] = r
    for ix in items:
        if ix not in seen:
            errs.append(f"Món {ix} ({items[ix]['name']}) chưa có quy tắc chia")
    if errs:
        return None, errs

    rows: list[list[dict]] = [[] for _ in names]
    for ix, it in items.items():
        r = seen[ix]
        sel = r.shares or [Share(member_name=n) for n in names]
        who = []
        for s in sel:
            k = norm(s.member_name)
            if k not in pos:
                errs.append(f"Món {ix}: '{s.member_name}' không phải thành viên")
            else:
                who.append((pos[k], s))
        if errs:
            continue
        if len({w for w, _ in who}) != len(who):
            errs.append(f"Món {ix}: một người xuất hiện hai lần trong quy tắc")
            continue
        if r.type == "exact":
            amts = [s.amount if s.amount is not None else -1 for _, s in who]
            if min(amts) < 0 or sum(amts) != it["amount"]:
                errs.append(f"Món {ix}: tổng exact {sum(amts)} khác thành tiền {it['amount']}")
                continue
        else:
            ws = [(names[w], (s.quantity or 1) if r.type == "by_person" else 1) for w, s in who]
            if any(x[1] < 1 for x in ws):
                errs.append(f"Món {ix}: số phần phải >= 1")
                continue
            amts = largest_remainder(it["amount"], ws)
        for (w, _), a in zip(who, amts):
            rows[w].append({"item_index": ix, "item_name": it["name"], "amount": a})
    if errs:
        return None, errs

    totals = [sum(x["amount"] for x in rw) for rw in rows]
    eq = plan.extra_charges_split == "equal"

    def split(amount):
        return largest_remainder(amount, [(n, 1 if eq else t) for n, t in zip(names, totals)])

    try:
        disc, svc, tax = (split(receipt.get(k) or 0) for k in ("discount", "service_charge", "tax"))
    except ValueError as e:
        return None, [str(e)]
    shares = []
    for i, n in enumerate(names):
        gross = totals[i] - disc[i] + svc[i] + tax[i]
        shares.append({"member_name": n, "items_detail": rows[i], "items_total": totals[i],
                       "discount_share": disc[i], "service_charge_share": svc[i], "tax_share": tax[i],
                       "gross": gross, "prepaid": plan.members[i].prepaid,
                       "is_payer": keys[i] == norm(plan.payer)})
    return shares, validate(receipt, plan, shares)


def validate(receipt: dict, plan: Plan, shares: list[dict]) -> list[str]:
    """Kiểm tra độc lập kết quả: tổng khớp, không ai âm, không món nào bị tính hai lần."""
    errs = []
    g = sum(s["gross"] for s in shares)
    if g != receipt["total"]:
        errs.append(f"Tổng các phần ({g}) khác tổng hóa đơn ({receipt['total']})")
    for s in shares:
        if s["gross"] < 0:
            errs.append(f"Phần của {s['member_name']} bị âm ({s['gross']})")
    for it in receipt["items"]:
        got = sum(r["amount"] for s in shares for r in s["items_detail"] if r["item_index"] == it["index"])
        if got != it["amount"]:
            errs.append(f"Món {it['index']} được phân bổ {got}, thành tiền {it['amount']} (thiếu hoặc tính hai lần)")
    for key, tot in (("discount_share", receipt.get("discount") or 0),
                     ("service_charge_share", receipt.get("service_charge") or 0),
                     ("tax_share", receipt.get("tax") or 0)):
        if sum(s[key] for s in shares) != tot:
            errs.append(f"Tổng {key} khác khoản trên hóa đơn ({tot})")
    return errs


def amount_due(share: dict) -> int:
    """Người ứng tiền đã trả cả hóa đơn nên không phải chuyển; người khác trả phần mình trừ tiền ứng trước."""
    return 0 if share["is_payer"] else max(share["gross"] - share["prepaid"], 0)
