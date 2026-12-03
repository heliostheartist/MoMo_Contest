"""Issue codes raised by verification."""
from enum import Enum


class Code(str, Enum):
    LINE_MATH = "LINE_MATH"
    LINE_MATH_MINOR = "LINE_MATH_MINOR"
    SUM_MISMATCH = "SUM_MISMATCH"
    TOTAL_MISMATCH = "TOTAL_MISMATCH"
    ROUNDING = "ROUNDING"
    ADJ_SIGN = "ADJ_SIGN"
    ADJ_PCT = "ADJ_PCT"
    ADJ_PCT_MINOR = "ADJ_PCT_MINOR"
    ADJ_UNPRINTED = "ADJ_UNPRINTED"
    NO_ITEMS = "NO_ITEMS"
    EMPTY = "EMPTY"
    READS_DISAGREE = "READS_DISAGREE"


# Codes whose arithmetic is confirmed by another invariant: they do not make a receipt untrusted.
MINOR_CODES = frozenset({Code.LINE_MATH_MINOR, Code.ROUNDING, Code.ADJ_PCT_MINOR})
