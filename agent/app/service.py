"""Lưu trong bộ nhớ + vòng đề xuất/kiểm tra (tối đa 3 vòng)."""
import secrets
import threading
from typing import Callable, Optional
from pydantic import ValidationError
from . import rules as rules_mod
from .money import Plan, compute, norm, amount_due

MAX_ROUNDS = 3


def _log(msg):
    from .llm import log
    log(msg)

LOCK = threading.RLock()
BILLS: dict[str, dict] = {}
PAYMENTS: dict[str, tuple[str, str]] = {}  # payment_id -> (bill_id, member_key)


class AllocationFailed(Exception):
    def __init__(self, errors: list[str], rounds: int):
        self.errors, self.rounds = errors, rounds
        super().__init__("; ".join(errors))


def _rule_sig(rule) -> tuple:
    return (rule.type, tuple(sorted((norm(s.member_name), s.quantity or 1 if rule.type == "by_person" else None, s.amount)
                                    for s in rule.shares)))


def _feedback_scope_errors(old: Plan, new: Plan, who: str) -> list[str]:
    """Người gửi phản hồi chỉ được đổi món liên quan tới mình; không đổi thành viên, người ứng, khoản ứng trước."""
    errs = []
    k = norm(who)
    if {norm(m.name): m.prepaid for m in old.members} != {norm(m.name): m.prepaid for m in new.members}:
        errs.append("Không được đổi danh sách thành viên hoặc tiền ứng trước khi sửa phản hồi")
    if norm(old.payer) != norm(new.payer):
        errs.append("Không được đổi người ứng tiền")
    if old.extra_charges_split != new.extra_charges_split:
        errs.append("Không được đổi cách chia phí/thuế/giảm giá")
    omap = {r.item_index: r for r in old.rules}
    for r in new.rules:
        o = omap.get(r.item_index)
        if o is None:
            continue
        mine = lambda rule: not rule.shares or any(norm(s.member_name) == k for s in rule.shares)
        if not (mine(o) or mine(r)) and _rule_sig(o) != _rule_sig(r):
            errs.append(f"Món {r.item_index} không liên quan tới {who} nhưng bị đổi quy tắc")
    return errs


def build(receipt: dict, description: str, prev: Optional[Plan] = None, feedback: Optional[str] = None,
          who: Optional[str] = None):
    """Vòng: model đề xuất -> code tính + kiểm tra -> lỗi cụ thể gửi lại model. Tối đa MAX_ROUNDS lần."""
    errors: list[str] = []
    for rnd in range(1, MAX_ROUNDS + 1):
        _log(f"vòng kiểm tra {rnd}/{MAX_ROUNDS}" + (f", gửi lại {len(errors)} lỗi cho model" if errors else ""))
        try:
            plan = rules_mod.propose(receipt, description, prev, errors or None, feedback, who)
        except (ValidationError, ValueError, KeyError, TypeError) as e:
            errors = [f"Đầu ra không đúng schema: {str(e)[:200]}"]
            continue
        shares, errors = compute(receipt, plan)
        if not errors and prev is not None and who:
            errors = _feedback_scope_errors(prev, plan, who)
        if not errors:
            return plan, shares, rnd
    raise AllocationFailed(errors, MAX_ROUNDS)


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(8)}"


def attach_payments(bill: dict, shares: list[dict]):
    for s in shares:
        key = norm(s["member_name"])
        pid = bill["payment_ids"].get(key)
        if pid is None:
            pid = bill["payment_ids"][key] = new_id("pay")
            PAYMENTS[pid] = (bill["id"], key)
        s["payment_id"] = pid
        s["amount_due"] = amount_due(s)


def paid_status(bill: dict, s: dict) -> str:
    paid = bill["paid"].get(s["payment_id"], 0)
    if s["amount_due"] == 0 or paid >= s["amount_due"]:
        return "paid"
    return "partial" if paid > 0 else "pending"
