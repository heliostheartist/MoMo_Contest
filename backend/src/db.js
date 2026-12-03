import pg from "pg";

const { Pool } = pg;
export const pool = new Pool({
  ...(process.env.DATABASE_URL ? { connectionString: process.env.DATABASE_URL } : {}),
  // Vercel tạo pool theo từng function instance; giữ ít kết nối trên mỗi instance.
  max: process.env.VERCEL ? 1 : 10,
  idleTimeoutMillis: process.env.VERCEL ? 5_000 : 30_000,
  connectionTimeoutMillis: 10_000,
  ssl: process.env.DATABASE_SSL === "true" ? { rejectUnauthorized: false } : undefined,
});

let initialization;

export function initializeDatabase() {
  if (!process.env.DATABASE_URL) {
    throw new Error("DATABASE_URL chưa được cấu hình");
  }
  initialization ??= (async () => {
    await pool.query(`
    CREATE TABLE IF NOT EXISTS receipts (
      id UUID PRIMARY KEY,
      created_at TIMESTAMPTZ NOT NULL,
      data JSONB NOT NULL
    )
  `);
    await pool.query("CREATE INDEX IF NOT EXISTS receipts_created_at_idx ON receipts (created_at DESC)");
  })().catch((error) => {
    initialization = undefined;
    throw error;
  });
  return initialization;
}
