"""Đối chiếu số học trên hóa đơn. Code quyết định số, model chỉ đề xuất."""
import re
from .schema import Receipt, Issue

PCT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


def normalize(r: Receipt) -> Receipt:
    r = r.model_copy(deep=True)
    for a in r.adjustments:
        if a.kind == "discount" and a.amount > 0:
            a.amount = -a.amount
    for it in r.items:
        if it.qty <= 0:
            it.qty = 1
        if it.unit_price is None and it.qty == 1:
            it.unit_price = it.line_total
    return r


def _line_ok(it) -> bool:
    if it.unit_price is None:
        return True
    tol = 0 if float(it.qty).is_integer() else 500  # hàng cân ký được làm tròn
    return abs(it.qty * it.unit_price - it.line_total) <= tol


MINOR = {"LINE_MATH_MINOR", "ROUNDING", "ADJ_PCT_MINOR"}
# Model tự thêm dòng để bù cho khớp (nó tự khai trong nhãn) -> không phải số in trên bill, phải hỏi người dùng
UNPRINTED = re.compile(r"chênh lệch|không có nhãn|không rõ nhãn|không in|tự (thêm|tính)|suy ra|bù trừ|để khớp", re.I)
INCLUDED = re.compile(r"includ|incl\.|đã (bao )?gồm|bao gồm", re.I)


def _zeros(v):
    v, n = abs(v), 0
    while v and v % 10 == 0:
        v, n = v // 10, n + 1
    return n


def check(r: Receipt) -> list[Issue]:
    if not r.items:  # phiếu cà thẻ hợp lệ, nhưng tổng không có gì để đối chiếu -> luôn để người dùng xác nhận
        return [Issue(code="NO_ITEMS" if r.total > 0 else "EMPTY", fields=["total"],
                      message=f"Không thấy danh sách món. Tổng có đúng {r.total} không?" if r.total > 0 else "Không đọc được tổng")]
    issues = []
    bad = [i for i, it in enumerate(r.items) if not _line_ok(it)]
    s = sum(it.line_total for it in r.items)
    sum_ok = r.subtotal is None or s == r.subtotal
    for i in bad:
        it = r.items[i]
        code = "LINE_MATH_MINOR" if sum_ok and r.subtotal is not None else "LINE_MATH"
        issues.append(Issue(code=code, lines=[i], fields=[f"items[{i}]"],
                            message=f"Dòng {i+1} '{it.name}': {it.qty:g} x {it.unit_price} = {round(it.qty*it.unit_price)} nhưng thành tiền đọc được là {it.line_total}"))
    if not sum_ok:
        issues.append(Issue(code="SUM_MISMATCH", lines=bad, fields=["subtotal"],
                            message=f"Tổng các dòng = {s} nhưng tạm tính đọc được là {r.subtotal} (lệch {s - r.subtotal})"))
    base = r.subtotal if r.subtotal is not None else s
    adj = sum(a.amount for a in r.adjustments)
    diff = base + adj - r.total
    # làm tròn chỉ khi số tính ra "lẻ" (vd 61.849 sau thuế); 54.500 vs 54.000 là đọc sai, không phải làm tròn
    if diff and abs(diff) <= 500 and _zeros(r.total) > _zeros(base + adj) and _zeros(base + adj) < 2:
        issues.append(Issue(code="ROUNDING", fields=["total"], message=f"Tổng {r.total} là số làm tròn của {base + adj}"))
    total_ok = not diff or issues[-1:] and issues[-1].code == "ROUNDING"
    if diff and not total_ok:
        issues.append(Issue(code="TOTAL_MISMATCH", fields=["total"],
                            message=f"Tạm tính {base} + điều chỉnh {adj} = {base + adj} nhưng tổng đọc được là {r.total} (lệch {base + adj - r.total})"))
    for j, a in enumerate(r.adjustments):
        if UNPRINTED.search(a.label):
            issues.append(Issue(code="ADJ_UNPRINTED", fields=[f"adjustments[{j}]"],
                                message=f"Dòng '{a.label}' ({a.amount}) không in trên hóa đơn, chỉ được thêm cho khớp tổng"))
        if a.kind in ("service", "tax") and a.amount < 0:
            issues.append(Issue(code="ADJ_SIGN", fields=[f"adjustments[{j}]"], message=f"'{a.label}' là phí/thuế nhưng số âm"))
        m = PCT.search(a.label)
        if m:
            pct = float(m.group(1).replace(",", "."))
            prev = r.adjustments[:j]
            # % có thể tính trên tạm tính, trên số sau các điều chỉnh trước, hoặc chỉ sau giảm giá
            bases = {base, base + sum(x.amount for x in prev), base + sum(x.amount for x in prev if x.kind == "discount")}
            if all(abs(abs(a.amount) - pct * b / 100) > max(1000, pct * b / 100 * 0.02) for b in bases):
                # các phép cộng đã khớp thì tổng xác nhận số tiền; nhãn % có thể bị cắt ("5% + tax")
                issues.append(Issue(code="ADJ_PCT_MINOR" if sum_ok and total_ok else "ADJ_PCT", fields=[f"adjustments[{j}]"],
                                    message=f"'{a.label}': {m.group(0)} của {base} ≈ {round(pct * base / 100)} nhưng đọc được {a.amount}"))
    if r.total <= 0:
        issues.append(Issue(code="EMPTY", fields=["total"], message="Tổng không dương"))
    return issues


def autofix(r: Receipt) -> tuple[Receipt, list[str]]:
    """Sửa bằng code khi chỉ có đúng một cách làm mọi phép cộng khớp."""
    r = normalize(r)
    fixes = []
    if r.subtotal is not None:
        s = sum(it.line_total for it in r.items)
        cands = [i for i, it in enumerate(r.items) if not _line_ok(it)
                 and s - it.line_total + round(it.qty * it.unit_price) == r.subtotal]
        if len(cands) == 1:
            it = r.items[cands[0]]
            fixes.append(f"Dòng {cands[0]+1}: thành tiền {it.line_total} -> {round(it.qty*it.unit_price)} (khớp SL x đơn giá và tạm tính)")
            it.line_total = round(it.qty * it.unit_price)
    # Bill in "Tổng tiền đã giảm": chỉ giữ nhóm dòng giảm giá cộng đúng bằng số đó (vd "KM Masan" in để biết, không trừ)
    disc = [a for a in r.adjustments if a.kind == "discount"]
    if r.discount_total is not None and disc and sum(a.amount for a in disc) != -abs(r.discount_total):
        from itertools import combinations
        want = -abs(r.discount_total)
        subs = [c for k in range(len(disc) + 1) for c in combinations(disc, k) if sum(a.amount for a in c) == want]
        if len(subs) == 1:
            drop = [a for a in disc if a not in subs[0]]
            fixes.append("Bỏ " + ", ".join(f"'{a.label}' ({a.amount})" for a in drop)
                         + f": bill in tổng đã giảm {want}, các dòng này không trừ vào tổng")
            r.adjustments = [a for a in r.adjustments if a not in drop]
    # Tạm tính là số duy nhất lệch: các dòng + điều chỉnh = tổng đúng từng đồng -> tạm tính đọc sai
    s = sum(it.line_total for it in r.items)
    if r.subtotal is not None and r.subtotal != s and s + sum(a.amount for a in r.adjustments) == r.total:
        fixes.append(f"Tạm tính {r.subtotal} -> {s} (các dòng + điều chỉnh khớp đúng tổng)")
        r.subtotal = s
    # Thuế "đã bao gồm" bị cộng thêm: bỏ đi nếu nhãn nói đã gồm và bỏ xong thì tổng khớp đúng
    base = r.subtotal if r.subtotal is not None else sum(it.line_total for it in r.items)
    for j, a in enumerate(r.adjustments):
        if INCLUDED.search(a.label) and base + sum(x.amount for x in r.adjustments) - a.amount == r.total:
            fixes.append(f"Bỏ '{a.label}' ({a.amount}): thuế đã gồm trong giá, không cộng thêm")
            del r.adjustments[j]
            break
    return r, fixes


def is_money_ok(issues: list[Issue]) -> bool:
    return all(i.code in MINOR for i in issues)


def uncertain(issues: list[Issue]) -> tuple[list[int], list[str]]:
    lines, fields = set(), set()
    for i in issues:
        if i.code in MINOR:
            continue
        lines.update(i.lines)
        fields.update(i.fields)
    return sorted(lines), sorted(fields)
