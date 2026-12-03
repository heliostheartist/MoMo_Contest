"""Schema chung cho hóa đơn. Mọi số tiền là số nguyên đồng (VND)."""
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
    amount: int  # giảm giá là số âm


class Receipt(BaseModel):
    merchant: Optional[str] = None
    date: Optional[str] = None
    items: list[Item]
    subtotal: Optional[int] = None
    adjustments: list[Adjustment] = []
    discount_total: Optional[int] = None  # dòng "Tổng tiền đã giảm" in trên bill (nếu có)
    total: int  # số phải trả, không phải tiền khách đưa hay tiền thối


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
