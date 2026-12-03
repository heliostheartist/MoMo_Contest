"""Domain models. All money amounts are integer Vietnamese dong."""
from typing import Literal, Optional

from pydantic import BaseModel


class Item(BaseModel):
    name: str
    qty: float = 1
    unit_price: Optional[int] = None
    line_total: int


class Adjustment(BaseModel):
    label: str
    kind: Literal["discount", "service", "tax", "other"]
    amount: int  # signed: discounts are negative


class Receipt(BaseModel):
    merchant: Optional[str] = None
    date: Optional[str] = None
    items: list[Item]
    subtotal: Optional[int] = None
    adjustments: list[Adjustment] = []
    discount_total: Optional[int] = None  # printed "total discount" line, when present
    total: int  # amount payable; not the cash handed over or the change


class Issue(BaseModel):
    code: str
    message: str
    lines: list[int] = []
    fields: list[str] = []


class ReadResult(BaseModel):
    receipt: Optional[Receipt]
    issues: list[Issue]
    uncertain_lines: list[int]
    uncertain_fields: list[str]
    consistent: bool
    rounds: int
    mode: str
    model: str
    latency_s: float
    usage: dict
    trace: list[dict] = []
