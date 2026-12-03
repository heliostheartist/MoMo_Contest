"""Maps a read receipt onto the team's `schemas/receipt.schema.json` (writable part, no id or created_at).

The backend (validate.js) requires an integer quantity >= 1, at least one item, subtotal == sum of amounts and
total == subtotal - discount + service_charge + tax. A receipt that does not balance is returned with ready=False so
the user fixes it first.
"""
from .check import check, is_money_ok, uncertain
from .messages import msg, vnd
from .models import Adjustment, Issue, ReadResult, Receipt


def _issue_notes_by_line(issues: list[Issue]) -> dict[int, list[str]]:
    notes: dict[int, list[str]] = {}
    for issue in issues:
        for line in issue.lines:
            notes.setdefault(line, []).append(issue.message)
    return notes


def _item_to_team(index: int, item, flagged: set[int], issue_notes: dict[int, list[str]]) -> dict:
    qty, unit_price, note = item.qty, item.unit_price, None
    if not float(qty).is_integer() or qty < 1 or unit_price is None:
        # Weighed goods or no printed unit price: the schema needs an integer quantity, so keep 1 x line total.
        if unit_price is not None:
            note = msg("TEAM_WEIGHED_NOTE", qty=f"{qty:g}".replace(".", ","), unit_price=vnd(unit_price))
        qty, unit_price = 1, item.line_total
    elif round(qty) * unit_price != item.line_total:
        note = msg("TEAM_LINE_MISMATCH_NOTE", qty=round(qty), unit_price=vnd(unit_price), line_total=vnd(item.line_total))
    if index in issue_notes:
        note = "; ".join(filter(None, [note] + issue_notes[index]))
    return dict(
        index=index + 1,
        name=item.name.strip() or msg("TEAM_FALLBACK_LINE_NAME", n=index + 1),
        quantity=int(round(qty)),
        unit_price=max(0, unit_price),
        amount=max(0, item.line_total),
        confidence="low" if index in flagged else "high",
        note=note,
    )


def _team_charges(adjustments: list[Adjustment]) -> tuple[int, int, int]:
    """The shared schema has only discount, service_charge and tax: "other" lines (rounding, surcharges) fold in by sign."""
    discount = -sum(a.amount for a in adjustments if a.kind == "discount" or (a.kind == "other" and a.amount < 0))
    service = sum(a.amount for a in adjustments if a.kind == "service" or (a.kind == "other" and a.amount > 0))
    tax = sum(a.amount for a in adjustments if a.kind == "tax")
    return discount, service, tax


def to_team(receipt: Receipt, issues: list[Issue] | None = None) -> dict:
    issues = check(receipt) if issues is None else issues
    flagged = set(uncertain(issues)[0])
    notes = _issue_notes_by_line(issues)
    items = [_item_to_team(i, item, flagged, notes) for i, item in enumerate(receipt.items)]
    if not items:  # card slip: only a total
        items = [dict(index=1, name=msg("TEAM_NO_ITEMS_NAME"), quantity=1, unit_price=receipt.total, amount=receipt.total,
                      confidence="low", note=msg("TEAM_NO_ITEMS_NOTE"))]

    subtotal = sum(item["amount"] for item in items)
    discount, service, tax = _team_charges(receipt.adjustments)
    remainder = receipt.total - (subtotal - discount + service + tax)  # leftover rounding (minor ROUNDING issue)
    if remainder < 0:
        discount -= remainder
    elif remainder > 0:
        service += remainder
    ready = is_money_ok(issues) and bool(receipt.items) and discount <= subtotal and min(discount, service, tax) >= 0
    return dict(
        restaurant_name=receipt.merchant,
        currency="VND",
        items=items,
        subtotal=subtotal,
        discount=discount or None,
        service_charge=service or None,
        tax=tax or None,
        total=subtotal - max(discount, 0) + max(service, 0) + max(tax, 0) if ready else receipt.total,
        total_printed=receipt.total,
        ready=ready,  # True: POST straight to /api/receipts; False: ask about the confidence=low lines first
        issues=[issue.message for issue in issues],
    )


def from_result(result: ReadResult) -> dict | None:
    return to_team(result.receipt, result.issues) if result.receipt is not None else None
