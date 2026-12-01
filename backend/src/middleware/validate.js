/** Validate the writable fields of a receipt before creating a record. */
export function validateReceipt(req, res, next) {
  const body = req.body;
  const errors = [];

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return res.status(400).json({
      error: "validation_error",
      message: "Dữ liệu đầu vào không hợp lệ",
      details: ["Body phải là một đối tượng JSON"],
    });
  }

  if (!Array.isArray(body.items) || body.items.length === 0) {
    errors.push("items là bắt buộc và phải có ít nhất 1 món");
  } else {
    const indexes = new Set();
    body.items.forEach((item, i) => {
      if (!item || typeof item !== "object" || Array.isArray(item)) {
        errors.push(`items[${i}] phải là một đối tượng`);
        return;
      }
      if (typeof item.name !== "string" || !item.name.trim())
        errors.push(`items[${i}].name là bắt buộc`);
      if (!Number.isSafeInteger(item.quantity) || item.quantity < 1)
        errors.push(`items[${i}].quantity phải là số nguyên ≥ 1`);
      if (!Number.isSafeInteger(item.unit_price) || item.unit_price < 0)
        errors.push(`items[${i}].unit_price phải là số nguyên ≥ 0`);
      if (!Number.isSafeInteger(item.amount) || item.amount < 0)
        errors.push(`items[${i}].amount phải là số nguyên ≥ 0`);
      if (item.index !== undefined && (!Number.isSafeInteger(item.index) || item.index < 1))
        errors.push(`items[${i}].index phải là số nguyên ≥ 1`);
      const index = item.index ?? i + 1;
      if (indexes.has(index)) errors.push(`items[${i}].index bị trùng`);
      indexes.add(index);
    });
  }

  const itemSum = Array.isArray(body.items) ? body.items.reduce((sum, item) => sum + (Number.isSafeInteger(item?.amount) ? item.amount : 0), 0) : 0;
  if (!Number.isSafeInteger(itemSum)) errors.push("Tổng thành tiền các món vượt giới hạn số an toàn");
  if (body.subtotal !== undefined && body.subtotal !== itemSum)
    errors.push("subtotal phải bằng tổng amount của các món");
  const subtotal = body.subtotal ?? itemSum;
  const discount = body.discount ?? 0;
  const expectedTotal = subtotal - discount + (body.service_charge ?? 0) + (body.tax ?? 0);
  if (discount > subtotal) errors.push("discount không được lớn hơn subtotal");
  if (!Number.isSafeInteger(expectedTotal) || expectedTotal < 0) errors.push("Tổng hóa đơn tính được không hợp lệ");
  if (body.total !== undefined && body.total !== expectedTotal)
    errors.push("total phải bằng subtotal - discount + service_charge + tax");

  for (const field of ["subtotal", "service_charge", "tax", "discount", "total", "total_printed"]) {
    if (body[field] !== undefined && body[field] !== null &&
        (!Number.isSafeInteger(body[field]) || body[field] < 0)) {
      errors.push(`${field} phải là số nguyên không âm`);
    }
  }

  if (body.image_url !== undefined && body.image_url !== null) {
    try {
      if (typeof body.image_url !== "string") throw new Error();
      const url = new URL(body.image_url);
      if (!url.protocol) throw new Error();
    } catch {
      errors.push("image_url phải là URI hợp lệ");
    }
  }

  if (errors.length > 0) {
    return res.status(400).json({
      error: "validation_error",
      message: "Dữ liệu đầu vào không hợp lệ",
      details: errors,
    });
  }

  next();
}
