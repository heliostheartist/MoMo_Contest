/**
 * Kiểm tra chéo số liệu hóa đơn.
 * Chạy bởi mã nguồn, không phải mô hình.
 */
export function crossCheck({ items, subtotal, total, total_printed }) {
  // Tổng amount các dòng có bằng subtotal không
  const itemsSum = items.reduce((sum, item) => sum + item.amount, 0);
  const items_sum_matches_subtotal = itemsSum === subtotal;

  // total có bằng total_printed không
  const total_matches_printed =
    total_printed != null ? total === total_printed : null;

  // Các dòng mà quantity × unit_price ≠ amount
  const flagged_items = items
    .filter((item) => item.quantity * item.unit_price !== item.amount)
    .map((item) => item.index);

  return {
    items_sum_matches_subtotal,
    total_matches_printed,
    flagged_items,
  };
}
