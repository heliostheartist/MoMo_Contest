"""Arithmetic invariants of a receipt.

The model only transcribes; this module decides which numbers can be trusted.
"""
import re

from .codes import MINOR_CODES, Code
from .config import settings
from .messages import msg
from .models import Issue, Item, Receipt

PERCENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")

# Labels the model uses when it invents a balancing line (it declares so in the label itself).
UNPRINTED_LABEL = re.compile(r"chênh lệch|không có nhãn|không rõ nhãn|không in|tự (thêm|tính)|suy ra|bù trừ|để khớp", re.I)


def line_total_matches(item: Item) -> bool:
    """qty x unit price == line total; weighed goods (fractional qty) are rounded by the shop."""
    if item.unit_price is None:
        return True
    tolerance = 0 if float(item.qty).is_integer() else settings.weighed_line_tolerance
    return abs(item.qty * item.unit_price - item.line_total) <= tolerance


def _trailing_zeros(value: int) -> int:
    value, zeros = abs(value), 0
    while value and value % 10 == 0:
        value, zeros = value // 10, zeros + 1
    return zeros


def _is_rounding(printed_total: int, computed: int) -> bool:
    """A real rounding step: a small gap, the printed total is rounder, and the computed value is not
    already round (61.849 -> 61.850 is rounding; 54.500 vs 54.000 is a misread)."""
    gap = abs(computed - printed_total)
    return 0 < gap <= settings.rounding_tolerance and _trailing_zeros(printed_total) > _trailing_zeros(computed) and _trailing_zeros(computed) < 2


def _percent_matches(adjustment, bases: set[int], percent: float) -> bool:
    for base in bases:
        expected = percent * base / 100
        if abs(abs(adjustment.amount) - expected) <= max(settings.percent_tolerance_abs, expected * settings.percent_tolerance_rel):
            return True
    return False


def check(receipt: Receipt) -> list[Issue]:
    if not receipt.items:
        # A card slip is legitimate, but the total has nothing to be checked against: always ask the user.
        if receipt.total > 0:
            return [Issue(code=Code.NO_ITEMS, fields=["total"], message=msg("NO_ITEMS", total=receipt.total))]
        return [Issue(code=Code.EMPTY, fields=["total"], message=msg("EMPTY_TOTAL"))]

    issues: list[Issue] = []
    bad_lines = [i for i, item in enumerate(receipt.items) if not line_total_matches(item)]
    items_sum = sum(item.line_total for item in receipt.items)
    sum_ok = receipt.subtotal is None or items_sum == receipt.subtotal

    for i in bad_lines:
        item = receipt.items[i]
        # If the printed subtotal confirms the line totals, only the unit price was misread.
        code = Code.LINE_MATH_MINOR if sum_ok and receipt.subtotal is not None else Code.LINE_MATH
        issues.append(Issue(code=code, lines=[i], fields=[f"items[{i}]"], message=msg(
            "LINE_MATH", n=i + 1, name=item.name, qty=f"{item.qty:g}", unit_price=item.unit_price,
            expected=round(item.qty * item.unit_price), line_total=item.line_total)))
    if not sum_ok:
        issues.append(Issue(code=Code.SUM_MISMATCH, lines=bad_lines, fields=["subtotal"], message=msg(
            "SUM_MISMATCH", items_sum=items_sum, subtotal=receipt.subtotal, delta=items_sum - receipt.subtotal)))

    base = receipt.subtotal if receipt.subtotal is not None else items_sum
    adjustments = sum(a.amount for a in receipt.adjustments)
    computed = base + adjustments
    total_ok = computed == receipt.total
    if not total_ok and _is_rounding(receipt.total, computed):
        total_ok = True
        issues.append(Issue(code=Code.ROUNDING, fields=["total"], message=msg("ROUNDING", total=receipt.total, computed=computed)))
    if not total_ok:
        issues.append(Issue(code=Code.TOTAL_MISMATCH, fields=["total"], message=msg(
            "TOTAL_MISMATCH", base=base, adjustments=adjustments, computed=computed, total=receipt.total, delta=computed - receipt.total)))

    for j, adjustment in enumerate(receipt.adjustments):
        field = [f"adjustments[{j}]"]
        if UNPRINTED_LABEL.search(adjustment.label):
            issues.append(Issue(code=Code.ADJ_UNPRINTED, fields=field, message=msg(
                "ADJ_UNPRINTED", label=adjustment.label, amount=adjustment.amount)))
        if adjustment.kind in ("service", "tax") and adjustment.amount < 0:
            issues.append(Issue(code=Code.ADJ_SIGN, fields=field, message=msg("ADJ_SIGN", label=adjustment.label)))
        match = PERCENT.search(adjustment.label)
        if match:
            percent = float(match.group(1).replace(",", "."))
            before = receipt.adjustments[:j]
            # The percentage may apply to the subtotal, to the running amount, or to the amount after discounts only.
            bases = {
                base,
                base + sum(a.amount for a in before),
                base + sum(a.amount for a in before if a.kind == "discount"),
            }
            if not _percent_matches(adjustment, bases, percent):
                # When the sums already match, the total confirms the amount; the label is just truncated ("5% + tax").
                code = Code.ADJ_PCT_MINOR if sum_ok and total_ok else Code.ADJ_PCT
                issues.append(Issue(code=code, fields=field, message=msg(
                    "ADJ_PCT", label=adjustment.label, percent=match.group(0), base=base,
                    expected=round(percent * base / 100), amount=adjustment.amount)))

    if receipt.total <= 0:
        issues.append(Issue(code=Code.EMPTY, fields=["total"], message=msg("NON_POSITIVE_TOTAL")))
    return issues


def is_money_ok(issues: list[Issue]) -> bool:
    return all(issue.code in MINOR_CODES for issue in issues)


def uncertain(issues: list[Issue]) -> tuple[list[int], list[str]]:
    """Lines and fields the user has to confirm."""
    lines: set[int] = set()
    fields: set[str] = set()
    for issue in issues:
        if issue.code in MINOR_CODES:
            continue
        lines.update(issue.lines)
        fields.update(issue.fields)
    return sorted(lines), sorted(fields)
