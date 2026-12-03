"""Receipt reading pipeline.

Modes (all share the same extraction prompt and verification):
  single  one model call, trusted as is (baseline)
  check   one call + arithmetic verification
  vote    independent reads + verification (production default)
  agent   verification + feeding the discrepancy back to the model; kept only to reproduce the ablation,
          because the model then invents numbers that balance
"""
import sys
import time
from enum import Enum
from typing import Optional

from . import imaging, llm
from .check import check, is_money_ok, uncertain
from .codes import MINOR_CODES
from .consensus import vote
from .extraction import Caller, Session, parse_extraction
from .models import Issue, ReadResult, Receipt
from .repair import autofix
from .resources import render


class Mode(str, Enum):
    SINGLE = "single"
    CHECK = "check"
    VOTE = "vote"
    AGENT = "agent"


def _blocking_issues(receipt: Receipt) -> list[Issue]:
    return [issue for issue in check(receipt) if issue.code not in MINOR_CODES]


def _repair_with_hints(session: Session, receipt: Receipt, encoded, decoded, max_rounds: int, zoom: bool, repair_model: str) -> tuple[Receipt, int]:
    rounds = 0
    while rounds < max_rounds:
        receipt, fixes = autofix(receipt)
        if fixes:
            session.trace.append({"step": "autofix", "fixes": fixes})
        issues = check(receipt)
        if is_money_ok(issues):
            break
        rounds += 1
        prompt = render("repair_user", previous=receipt.model_dump_json(),
                        issues="\n".join(f"- {issue.message}" for issue in issues if issue.code not in MINOR_CODES))
        retried, error = parse_extraction(session.extract([encoded] + (imaging.zoomed_halves(decoded) if zoom else []), prompt, repair_model))
        accepted = retried is not None and len(_blocking_issues(retried)) < len(_blocking_issues(receipt))
        session.trace.append({"step": f"repair{rounds}", "issues": [issue.code for issue in issues], "accepted": accepted, "error": error})
        if accepted:
            receipt = retried
    receipt, fixes = autofix(receipt)
    if fixes:
        session.trace.append({"step": "autofix", "fixes": fixes})
    return receipt, rounds


def read(image: bytes, mode: Mode | str = Mode.VOTE, model: Optional[str] = None, max_rounds: int = 2, zoom: bool = True,
         enhance: bool = False, repair_model: Optional[str] = None, caller: Optional[Caller] = None) -> ReadResult:
    """Reads a receipt photo. `caller` replaces the default LLM transport (used by the agent service)."""
    mode = Mode(mode)
    started = time.time()
    session = Session(model or llm.default_model(), caller)
    repair_model = repair_model or session.model

    decoded = imaging.decode(image)
    if enhance:
        decoded = imaging.enhance(decoded)
    encoded = imaging.encode_jpeg(decoded)

    extra: list[Issue] = []
    rounds = 0
    if mode is Mode.VOTE:
        receipt, extra, rounds = vote(session, encoded)
    else:
        receipt, error = parse_extraction(session.extract([encoded]))
        session.trace.append({"step": "extract", "error": error})
        if mode is Mode.AGENT and receipt is not None:
            receipt, rounds = _repair_with_hints(session, receipt, encoded, decoded, max_rounds, zoom, repair_model)

    issues = (check(receipt) + extra) if receipt is not None and mode is not Mode.SINGLE else []
    lines, fields = uncertain(issues)
    return ReadResult(
        receipt=receipt, issues=issues, uncertain_lines=lines, uncertain_fields=fields,
        consistent=receipt is not None and is_money_ok(issues), rounds=rounds, mode=mode.value,
        model=session.model if repair_model == session.model else f"{session.model} -> {repair_model}",
        latency_s=round(time.time() - started, 2), usage=session.usage, trace=session.trace,
    )


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as photo:
        print(read(photo.read(), mode=sys.argv[2] if len(sys.argv) > 2 else Mode.VOTE).model_dump_json(indent=1))
