/**
 * Middleware xử lý lỗi chung.
 */
export function errorHandler(err, _req, res, _next) {
  console.error("Unhandled error:", err);
  res.status(500).json({
    error: "internal_error",
    message: "Lỗi máy chủ nội bộ",
  });
}
