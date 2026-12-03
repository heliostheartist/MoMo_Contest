import express from "express";
import cors from "cors";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { receiptsRouter } from "./routes/receipts.js";
import { healthRouter } from "./routes/health.js";
import { errorHandler } from "./middleware/error-handler.js";
import { initializeDatabase } from "./db.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const app = express();

app.use(cors());
app.use(express.json({ limit: "10mb" }));
app.use("/api/health", healthRouter);
app.use("/api/receipts", receiptsRouter);
app.use("/api/docs", express.static(join(__dirname, "docs")));
app.use(express.static(join(__dirname, "../../frontend/public")));
app.use((_req, res) => {
  res.sendFile(join(__dirname, "../../frontend/public/index.html"));
});
app.use(errorHandler);

// Initialize once per server process or serverless function instance.
await initializeDatabase();

export default app;
