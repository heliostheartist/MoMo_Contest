import express from "express";
import cors from "cors";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { receiptsRouter } from "./routes/receipts.js";
import { healthRouter } from "./routes/health.js";
import { errorHandler } from "./middleware/error-handler.js";
import { initializeDatabase, pool } from "./db.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json({ limit: "10mb" }));

// Routes
app.use("/api/health", healthRouter);
app.use("/api/receipts", receiptsRouter);

// Tài liệu API – phục vụ file tĩnh OpenAPI
app.use("/api/docs", express.static(join(__dirname, "docs")));

// Frontend tĩnh
app.use(express.static(join(__dirname, "../../frontend/public")));

// SPA fallback – trả index.html cho các route không khớp
app.use((_req, res) => {
  res.sendFile(join(__dirname, "../../frontend/public/index.html"));
});

// Error handler
app.use(errorHandler);

await initializeDatabase();
const server = app.listen(PORT, () => {
  console.log(`API server listening on port ${PORT}`);
  console.log(`API docs: http://localhost:${PORT}/api/docs/`);
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    server.close(async () => {
      await pool.end();
      process.exit(0);
    });
  });
}

export default app;
