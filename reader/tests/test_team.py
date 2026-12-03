"""The team-schema export must pass schemas/receipt.schema.json and the rules of backend/src/middleware/validate.js."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from receipt.models import Receipt
from receipt.repair import autofix, normalize
from receipt.team import to_team

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "schemas" / "receipt.schema.json").read_text(encoding="utf-8"))
V = Draft202012Validator(SCHEMA)


def backend_ok(t):
    """Mirrors validate.js: subtotal = sum of amounts, total = subtotal - discount + service + tax."""
    s = sum(i["amount"] for i in t["items"])
    exp = s - (t["discount"] or 0) + (t["service_charge"] or 0) + (t["tax"] or 0)
    return t["subtotal"] == s and t["total"] == exp and (t["discount"] or 0) <= s


def full(t):
    body = {k: v for k, v in t.items() if k not in ("ready", "issues")}
    return dict(body, id="00000000-0000-4000-8000-000000000000", created_at="2026-12-02T00:00:00Z")


def conv(**k):
    r, _ = autofix(normalize(Receipt(**k)))
    t = to_team(r)
    assert not list(V.iter_errors(full(t))), list(V.iter_errors(full(t)))
    return t


def test_restaurant_with_discount_service_tax():
    t = conv(items=[dict(name="Lẩu", qty=1, unit_price=300000, line_total=300000),
                    dict(name="Bia", qty=6, unit_price=20000, line_total=120000)], subtotal=420000,
             adjustments=[dict(label="Giảm 10%", kind="discount", amount=-42000),
                          dict(label="Phí phục vụ 5%", kind="service", amount=21000),
                          dict(label="VAT 8%", kind="tax", amount=31920)], total=430920)
    assert t["ready"] and backend_ok(t) and t["discount"] == 42000


def test_weighed_item_and_rounding():
    t = conv(items=[dict(name="Ba rọi", qty=0.248, unit_price=180000, line_total=44640),
                    dict(name="Táo", qty=1.214, unit_price=20500, line_total=24887)],
             adjustments=[dict(label="Làm tròn", kind="other", amount=-27)], total=69500)
    assert t["ready"] and backend_ok(t)
    assert t["items"][0]["quantity"] == 1 and t["items"][0]["note"].startswith("0,248")


def test_rounding_without_printed_line():
    t = conv(items=[dict(name="A", qty=1, unit_price=29499, line_total=29499)], total=29500)
    assert t["ready"] and backend_ok(t) and t["total"] == 29500


def test_mismatch_not_ready_and_line_flagged():
    t = conv(items=[dict(name="Cà phê", qty=2, unit_price=25000, line_total=56000),
                    dict(name="Bạc xỉu", qty=1, unit_price=29000, line_total=29000)], subtotal=90000, total=79000)
    assert not t["ready"] and t["items"][0]["confidence"] == "low" and t["issues"]


def test_pos_slip_without_items():
    t = conv(items=[], total=61400)
    assert not t["ready"] and len(t["items"]) == 1 and t["items"][0]["amount"] == 61400 and backend_ok(t)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
    print("ok")
