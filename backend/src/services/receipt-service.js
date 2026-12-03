import { randomUUID } from "node:crypto";
import { crossCheck } from "../utils/cross-check.js";
import { initializeDatabase, pool } from "../db.js";

/**
 * Tạo hóa đơn mới.
 * Hệ thống sinh id và created_at, chạy kiểm tra chéo tự động.
 */
export async function createReceipt(body) {
  await initializeDatabase();
  const id = randomUUID();
  const created_at = new Date().toISOString();

  // Tính subtotal từ items nếu chưa có
  const subtotal =
    body.subtotal ?? body.items.reduce((sum, item) => sum + item.amount, 0);

  // Tính total nếu chưa có
  const discount = body.discount ?? 0;
  const service_charge = body.service_charge ?? 0;
  const tax = body.tax ?? 0;
  const total = body.total ?? subtotal - discount + service_charge + tax;

  const items = body.items.map((item, i) => ({
    index: item.index ?? i + 1,
    name: item.name,
    quantity: item.quantity,
    unit_price: item.unit_price,
    amount: item.amount,
    confidence: item.confidence ?? "high",
    note: item.note ?? null,
  }));

  const receipt = {
    id,
    created_at,
    image_url: body.image_url ?? null,
    restaurant_name: body.restaurant_name ?? null,
    currency: "VND",
    items,
    subtotal,
    service_charge: body.service_charge ?? null,
    tax: body.tax ?? null,
    discount: body.discount ?? null,
    total,
    total_printed: body.total_printed ?? null,
    cross_check: crossCheck({
      items,
      subtotal,
      total,
      total_printed: body.total_printed ?? null,
    }),
  };

  await pool.query("INSERT INTO receipts (id, created_at, data) VALUES ($1, $2, $3)", [
    id,
    created_at,
    receipt,
  ]);
  return receipt;
}

/**
 * Đọc hóa đơn theo id.
 */
export async function getReceipt(id) {
  await initializeDatabase();
  const { rows } = await pool.query("SELECT data FROM receipts WHERE id = $1", [id]);
  return rows[0]?.data ?? null;
}

/**
 * Liệt kê hóa đơn, phân trang.
 */
export async function listReceipts({ limit = 20, offset = 0 }) {
  await initializeDatabase();
  const [{ rows }, countResult] = await Promise.all([
    pool.query(
      "SELECT data FROM receipts ORDER BY created_at DESC LIMIT $1 OFFSET $2",
      [limit, offset]
    ),
    pool.query("SELECT COUNT(*)::integer AS total FROM receipts"),
  ]);
  return {
    data: rows.map((row) => row.data),
    total: countResult.rows[0].total,
    limit,
    offset,
  };
}
