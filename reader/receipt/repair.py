"""Deterministic repairs. A repair is applied only when exactly one change makes the receipt balance."""
import re
from itertools import combinations

from .check import line_total_matches
from .messages import msg
from .models import Receipt

# "Tax included" labels: such a line is informational and must not be added to the total.
INCLUDED_LABEL = re.compile(r"includ|incl\.|đã (bao )?gồm|bao gồm", re.I)


def normalize(receipt: Receipt) -> Receipt:
    """Canonical form: discounts negative, positive qty, unit price filled for single units."""
    receipt = receipt.model_copy(deep=True)
    for adjustment in receipt.adjustments:
        if adjustment.kind == "discount" and adjustment.amount > 0:
            adjustment.amount = -adjustment.amount
    for item in receipt.items:
        if item.qty <= 0:
            item.qty = 1
        if item.unit_price is None and item.qty == 1:
            item.unit_price = item.line_total
    return receipt


def _items_sum(receipt: Receipt) -> int:
    return sum(item.line_total for item in receipt.items)


def _fix_single_line_total(receipt: Receipt, fixes: list[str]) -> None:
    """One line whose qty x price (instead of the printed line total) makes the items add up to the subtotal."""
    if receipt.subtotal is None:
        return
    total = _items_sum(receipt)
    candidates = [
        i for i, item in enumerate(receipt.items)
        if not line_total_matches(item) and total - item.line_total + round(item.qty * item.unit_price) == receipt.subtotal
    ]
    if len(candidates) == 1:
        item = receipt.items[candidates[0]]
        corrected = round(item.qty * item.unit_price)
        fixes.append(msg("FIX_LINE_TOTAL", n=candidates[0] + 1, old=item.line_total, new=corrected))
        item.line_total = corrected


def _fix_informational_discounts(receipt: Receipt, fixes: list[str]) -> None:
    """When a "total discount" is printed, keep the unique subset of discount lines that sums to it.

    Promotions printed for information only (not deducted from the total) are dropped.
    """
    discounts = [a for a in receipt.adjustments if a.kind == "discount"]
    if receipt.discount_total is None or not discounts:
        return
    printed = -abs(receipt.discount_total)
    if sum(a.amount for a in discounts) == printed:
        return
    subsets = [c for k in range(len(discounts) + 1) for c in combinations(discounts, k) if sum(a.amount for a in c) == printed]
    if len(subsets) == 1:
        dropped = [a for a in discounts if a not in subsets[0]]
        labels = ", ".join(f"'{a.label}' ({a.amount})" for a in dropped)
        fixes.append(msg("FIX_DROP_DISCOUNTS", labels=labels, printed=printed))
        receipt.adjustments = [a for a in receipt.adjustments if a not in dropped]


def _fix_misread_subtotal(receipt: Receipt, fixes: list[str]) -> None:
    """The subtotal is the only number that disagrees: lines + adjustments hit the total exactly."""
    total = _items_sum(receipt)
    if receipt.subtotal is not None and receipt.subtotal != total and total + sum(a.amount for a in receipt.adjustments) == receipt.total:
        fixes.append(msg("FIX_SUBTOTAL", old=receipt.subtotal, new=total))
        receipt.subtotal = total


def _fix_included_tax(receipt: Receipt, fixes: list[str]) -> None:
    """A tax marked as included was added on top: drop it if that makes the total exact."""
    base = receipt.subtotal if receipt.subtotal is not None else _items_sum(receipt)
    adjustments = sum(a.amount for a in receipt.adjustments)
    for index, adjustment in enumerate(receipt.adjustments):
        if INCLUDED_LABEL.search(adjustment.label) and base + adjustments - adjustment.amount == receipt.total:
            fixes.append(msg("FIX_DROP_INCLUDED_TAX", label=adjustment.label, amount=adjustment.amount))
            del receipt.adjustments[index]
            return


def autofix(receipt: Receipt) -> tuple[Receipt, list[str]]:
    """Returns the normalized receipt and a human-readable list of the repairs applied."""
    receipt = normalize(receipt)
    fixes: list[str] = []
    _fix_single_line_total(receipt, fixes)
    _fix_informational_discounts(receipt, fixes)
    _fix_misread_subtotal(receipt, fixes)
    _fix_included_tax(receipt, fixes)
    return receipt, fixes
