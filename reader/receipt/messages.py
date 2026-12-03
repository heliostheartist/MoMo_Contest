"""User-facing messages (Vietnamese). Keys are message ids; fields are filled by `msg`."""

_MESSAGES = {
    "NO_ITEMS": "Không thấy danh sách món. Tổng có đúng {total} không?",
    "EMPTY_TOTAL": "Không đọc được tổng",
    "NON_POSITIVE_TOTAL": "Tổng không dương",
    "LINE_MATH": "Dòng {n} '{name}': {qty} x {unit_price} = {expected} nhưng thành tiền đọc được là {line_total}",
    "SUM_MISMATCH": "Tổng các dòng = {items_sum} nhưng tạm tính đọc được là {subtotal} (lệch {delta})",
    "ROUNDING": "Tổng {total} là số làm tròn của {computed}",
    "TOTAL_MISMATCH": "Tạm tính {base} + điều chỉnh {adjustments} = {computed} nhưng tổng đọc được là {total} (lệch {delta})",
    "ADJ_UNPRINTED": "Dòng '{label}' ({amount}) không in trên hóa đơn, chỉ được thêm cho khớp tổng",
    "ADJ_SIGN": "'{label}' là phí/thuế nhưng số âm",
    "ADJ_PCT": "'{label}': {percent} của {base} ≈ {expected} nhưng đọc được {amount}",
    "READS_DISAGREE": "Các lần đọc độc lập ra số khác nhau ở {where}",
    "READS_DISAGREE_WHERE_ADJUSTMENTS": "phần giảm giá/phí/thuế hoặc tạm tính",
    "READS_DISAGREE_ALTERNATIVES": "; số khác đọc được: {values}",
    "FIX_LINE_TOTAL": "Dòng {n}: thành tiền {old} -> {new} (khớp SL x đơn giá và tạm tính)",
    "FIX_DROP_DISCOUNTS": "Bỏ {labels}: bill in tổng đã giảm {printed}, các dòng này không trừ vào tổng",
    "FIX_SUBTOTAL": "Tạm tính {old} -> {new} (các dòng + điều chỉnh khớp đúng tổng)",
    "FIX_DROP_INCLUDED_TAX": "Bỏ '{label}' ({amount}): thuế đã gồm trong giá, không cộng thêm",
    "RULES_INVALID_PREPAID": "Số tiền {name} đã ứng không hợp lệ",
    "RULES_UNKNOWN_ITEM": "Không tìm thấy món số {index} trên hóa đơn",
    "RULES_PREPAID_EXCEEDS_TOTAL": "Tổng tiền đã ứng ({prepaid}) lớn hơn tổng hóa đơn ({total})",
    "RULES_NO_MEMBERS": "Chưa nghe thấy tên thành viên nào",
    "TEAM_WEIGHED_NOTE": "{qty} x {unit_price}",
    "TEAM_LINE_MISMATCH_NOTE": "In {qty} x {unit_price} nhưng thành tiền {line_total}",
    "TEAM_FALLBACK_LINE_NAME": "Dòng {n}",
    "TEAM_NO_ITEMS_NAME": "Tổng hóa đơn (không có danh sách món)",
    "TEAM_NO_ITEMS_NOTE": "Hóa đơn không in món; cần người dùng xác nhận tổng",
}


def msg(key: str, **fields: object) -> str:
    return _MESSAGES[key].format(**fields)


def vnd(value: int) -> str:
    """12345 -> '12.345'."""
    return f"{value:,}".replace(",", ".")
