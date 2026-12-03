import express from "express";
import cors from "cors";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { receiptsRouter } from "./routes/receipts.js";
import { healthRouter } from "./routes/health.js";
import { errorHandler } from "./middleware/error-handler.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const app = express();

app.use(cors());
app.use(express.json({ limit: "10mb" }));
app.use("/api/health", healthRouter);
app.post("/api/read", express.raw({ type: "multipart/form-data", limit: "8mb" }), async (req, res, next) => {
  const readerUrl = process.env.RECEIPT_READER_URL || "http://localhost:8100/read";
  try {
    if (!req.body?.length) return res.status(400).json({ error: "missing_image", message: "Chọn ảnh hóa đơn trước" });
    const response = await fetch(readerUrl, {
      method: "POST",
      headers: { "content-type": req.headers["content-type"] },
      body: req.body,
    });
    const payload = await response.text();
    res.status(response.status).type("application/json").send(payload);
  } catch (error) { next(error); }
});
// Lời mô tả cách chia (nói hoặc gõ) -> quy tắc chia đã được bộ đọc kiểm tra.
app.post("/api/rules", async (req, res, next) => {
  const readerUrl = process.env.RECEIPT_READER_URL || "http://localhost:8100/read";
  const rulesUrl = process.env.RECEIPT_RULES_URL || readerUrl.replace(/\/read$/, "/rules");
  try {
    const response = await fetch(rulesUrl, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(req.body ?? {}),
    });
    res.status(response.status).type("application/json").send(await response.text());
  } catch (error) { next(error); }
});
app.use("/api/receipts", receiptsRouter);
app.use("/api/docs", express.static(join(__dirname, "docs")));
app.use(express.static(join(__dirname, "../../frontend/public")));
app.use((_req, res) => {
  res.sendFile(join(__dirname, "../../frontend/public/index.html"));
});
app.use(errorHandler);

export default app;
