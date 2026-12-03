from receipt.models import Receipt
from receipt.check import check, is_money_ok
from receipt.repair import autofix, normalize


def R(**k):
    base = dict(items=[dict(name="Cà phê", qty=2, unit_price=25000, line_total=50000),
                       dict(name="Bạc xỉu", qty=1, unit_price=29000, line_total=29000)],
                subtotal=79000, total=79000)
    base.update(k)
    return normalize(Receipt(**base))


def codes(r):
    return sorted(i.code for i in check(r))


def test_ok():
    assert codes(R()) == []


def test_discount_sign_and_service_pct():
    r = R(adjustments=[dict(label="Giảm 10%", kind="discount", amount=7900),
                       dict(label="Phí phục vụ 5%", kind="service", amount=3950)],
          total=79000 - 7900 + 3950)
    assert r.adjustments[0].amount == -7900
    assert codes(r) == []


def test_line_total_misread_autofixed():
    r = R(items=[dict(name="Cà phê", qty=2, unit_price=25000, line_total=56000),
                 dict(name="Bạc xỉu", qty=1, unit_price=29000, line_total=29000)])
    assert "SUM_MISMATCH" in codes(r)
    r2, fixes = autofix(r)
    assert fixes and codes(r2) == []


def test_unit_price_misread_is_minor():
    r = R(items=[dict(name="Cà phê", qty=2, unit_price=26000, line_total=50000),
                 dict(name="Bạc xỉu", qty=1, unit_price=29000, line_total=29000)])
    assert codes(r) == ["LINE_MATH_MINOR"] and is_money_ok(check(r))


def test_total_mismatch():
    assert codes(R(total=97000)) == ["TOTAL_MISMATCH"]


def test_bad_pct():
    r = R(adjustments=[dict(label="VAT 8%", kind="tax", amount=63200)], total=79000 + 6320)
    assert codes(r) == ["ADJ_PCT", "TOTAL_MISMATCH"]


def test_rounding_vs_misread():
    assert codes(R(subtotal=None, items=[dict(name="A", qty=1, unit_price=29499, line_total=29499)], total=29500)) == ["ROUNDING"]
    assert codes(R(subtotal=None, items=[dict(name="A", qty=1, unit_price=29500, line_total=29500)], total=29600)) == ["TOTAL_MISMATCH"]


def test_pct_label_truncated_but_sums_ok():
    r = R(adjustments=[dict(label="Service 5% +", kind="service", amount=12245)], total=79000 + 12245)
    assert codes(r) == ["ADJ_PCT_MINOR"] and is_money_ok(check(r))


def test_included_tax_dropped():
    r = R(adjustments=[dict(label="Total Tax Included", kind="tax", amount=7182)])
    assert "TOTAL_MISMATCH" in codes(r)
    r2, fixes = autofix(r)
    assert fixes and codes(r2) == []


def test_rounding_not_between_round_numbers():
    r = R(subtotal=None, items=[dict(name="A", qty=1, unit_price=12500, line_total=12500),
                                dict(name="B", qty=1, unit_price=42000, line_total=42000)], total=54000)
    assert codes(r) == ["TOTAL_MISMATCH"]


def test_subtotal_misread_autofixed():
    r = R(subtotal=73000)
    assert "SUM_MISMATCH" in codes(r)
    r2, fixes = autofix(r)
    assert fixes and r2.subtotal == 79000 and codes(r2) == []


def test_no_items_asks_user_to_confirm_total():
    r = normalize(Receipt(items=[], total=61400))
    assert codes(r) == ["NO_ITEMS"] and not is_money_ok(check(r))


def test_informational_promo_dropped_by_printed_discount_total():
    # VinMart: 9.000 + 13.600, "KM" -2.700 (deducted), "KM Masan" -1.000 (printed for information), total discount 2.700, total 19.900
    r = normalize(Receipt(items=[dict(name="Trà xanh", qty=1, unit_price=9000, line_total=9000),
                                 dict(name="Omachi", qty=1, unit_price=13600, line_total=13600)],
                          adjustments=[dict(label="KM", kind="discount", amount=-2700),
                                       dict(label="KM Masan", kind="discount", amount=-1000)],
                          discount_total=2700, total=19900))
    assert "TOTAL_MISMATCH" in codes(r)
    r2, fixes = autofix(r)
    assert fixes and codes(r2) == [] and [a.label for a in r2.adjustments] == ["KM"]


def test_no_guess_without_printed_discount_total():
    r = normalize(Receipt(items=[dict(name="Mì", qty=10, unit_price=4000, line_total=40000)],
                          adjustments=[dict(label="KM Masan", kind="discount", amount=-9000)], total=40000))
    r2, fixes = autofix(r)
    assert not fixes and "TOTAL_MISMATCH" in codes(r2)


def test_invented_balancing_line_flagged():
    r = normalize(Receipt(items=[dict(name="A", qty=1, unit_price=209000, line_total=209000)], subtotal=209000,
                          adjustments=[dict(label="Chênh lệch giữa Tổng số và Tổng cộng - không có nhãn trên hóa đơn",
                                            kind="other", amount=1000)], total=210000))
    assert codes(r) == ["ADJ_UNPRINTED"] and not is_money_ok(check(r))


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
    print("ok")
