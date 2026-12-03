"""Independent-read agreement protocol.

Reads share no information. Two reads agree when their key (multiset of non-zero line totals, total) is equal and the
arithmetic holds; otherwise a third read breaks the tie, and a receipt without a 2-read majority is returned for
confirmation together with the values that differ. The model is never told what disagreed: doing so made it invent
numbers that balance.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from .check import check, is_money_ok
from .codes import Code
from .config import settings
from .extraction import Session, parse_extraction
from .imaging import EncodedImage
from .messages import msg
from .models import Issue, Receipt
from .repair import autofix


def read_key(receipt: Receipt) -> tuple[tuple[int, ...], int]:
    return tuple(sorted(item.line_total for item in receipt.items if item.line_total)), receipt.total


def _one_read(session: Session, image: EncodedImage) -> Optional[Receipt]:
    receipt, error = parse_extraction(session.extract([image]))
    session.trace.append({"step": "extract", "error": error})
    return autofix(receipt)[0] if receipt is not None else None


def _disagreement(best: Receipt, others: list[Receipt]) -> Issue:
    own_totals = {item.line_total for item in best.items}
    lines = [i for i, item in enumerate(best.items) if any(item.line_total not in {x.line_total for x in o.items} for o in others)]
    fields = ["total"] if any(o.total != best.total for o in others) else []
    alternatives = sorted({x.line_total for o in others for x in o.items} - own_totals) if lines else []
    where = ", ".join([f"dòng {i + 1}" for i in lines] + (["tổng"] if fields else [])) or msg("READS_DISAGREE_WHERE_ADJUSTMENTS")
    text = msg("READS_DISAGREE", where=where)
    if alternatives:
        text += msg("READS_DISAGREE_ALTERNATIVES", values=alternatives)
    return Issue(code=Code.READS_DISAGREE, lines=lines, fields=fields, message=text)


def vote(session: Session, image: EncodedImage) -> tuple[Optional[Receipt], list[Issue], int]:
    """Returns (chosen receipt, extra issues, number of reads)."""
    with ThreadPoolExecutor(settings.vote_reads) as pool:
        reads = [r for r in pool.map(lambda _: _one_read(session, image), range(settings.vote_reads)) if r is not None]

    def balanced(receipt: Receipt) -> bool:
        return is_money_ok(check(receipt))

    first_round_agrees = len(reads) == settings.vote_reads and len({read_key(r) for r in reads}) == 1 and balanced(reads[0])
    if not first_round_agrees:
        tie_break = _one_read(session, image)
        if tie_break is not None:
            reads.append(tie_break)
    if not reads:
        return None, [], 0

    votes = Counter(read_key(r) for r in reads)
    best = max(reads, key=lambda r: (votes[read_key(r)], balanced(r)))
    agreed = votes[read_key(best)] >= 2 and balanced(best)
    session.trace.append({"step": "vote", "reads": len(reads), "agree": votes[read_key(best)], "accepted": agreed})
    extra = [] if agreed or len(reads) < 2 else [_disagreement(best, [r for r in reads if r is not best])]
    return best, extra, len(reads)
