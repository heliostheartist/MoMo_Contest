import { Router } from "express";
import {
  createReceipt,
  getReceipt,
  listReceipts,
} from "../services/receipt-service.js";
import { validateReceipt } from "../middleware/validate.js";
import { calculateAllocation } from "../services/allocation-service.js";

export const receiptsRouter = Router();

// POST /api/receipts – tạo hóa đơn mới
receiptsRouter.post("/", validateReceipt, async (req, res, next) => {
  try {
    const receipt = await createReceipt(req.body);
    console.info("Receipt created:", { id: receipt.id });
    res.status(201).json(receipt);
  } catch (err) {
    next(err);
  }
});

// GET /api/receipts/:id – đọc một hóa đơn
receiptsRouter.get("/:id", async (req, res, next) => {
  try {
    const receipt = await getReceipt(req.params.id);
    if (!receipt) {
      return res.status(404).json({
        error: "not_found",
        message: `Không tìm thấy hóa đơn ${req.params.id}`,
      });
    }
    res.json(receipt);
  } catch (err) {
    next(err);
  }
});

// POST /api/receipts/:id/allocation/preview – tính tiền từ quy tắc do người dùng duyệt.
receiptsRouter.post("/:id/allocation/preview", async (req, res, next) => {
  try {
    const requestedId = req.params.id;
    const receipt = await getReceipt(requestedId);
    console.info("Allocation preview receipt lookup:", {
      requestedId,
      found: Boolean(receipt),
      receiptId: receipt?.id ?? null,
    });
    if (!receipt) return res.status(404).json({ error: "not_found", message: "Không tìm thấy hóa đơn" });
    res.json(calculateAllocation(receipt, req.body));
  } catch (err) {
    if (err instanceof TypeError || err.message) return res.status(400).json({ error: "allocation_error", message: err.message });
    next(err);
  }
});

// GET /api/receipts – danh sách hóa đơn (phân trang)
receiptsRouter.get("/", async (req, res, next) => {
  try {
    const requestedLimit = Number.parseInt(req.query.limit, 10);
    const requestedOffset = Number.parseInt(req.query.offset, 10);
    const limit = Number.isNaN(requestedLimit) ? 20 : Math.min(Math.max(requestedLimit, 1), 100);
    const offset = Number.isNaN(requestedOffset) ? 0 : Math.max(requestedOffset, 0);
    const result = await listReceipts({ limit, offset });
    res.json(result);
  } catch (err) {
    next(err);
  }
});
