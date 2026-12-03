import express, { Router } from "express";

export const readerRouter = Router();

const MAX_IMAGE_BYTES = "8mb";

// RECEIPT_READER_URL points at the reader's /read endpoint; the other endpoints live next to it.
function readerEndpoint(name) {
  const readUrl = process.env.RECEIPT_READER_URL || "http://localhost:8100/read";
  return readUrl.replace(/\/read$/, `/${name}`);
}

async function forward(res, url, init) {
  const response = await fetch(url, init);
  res.status(response.status).type("application/json").send(await response.text());
}

// POST /api/read: receipt photo (multipart) -> extracted receipt and verification result.
readerRouter.post("/read", express.raw({ type: "multipart/form-data", limit: MAX_IMAGE_BYTES }), async (req, res, next) => {
  try {
    if (!req.body?.length) {
      return res.status(400).json({ error: "missing_image", message: "Chọn ảnh hóa đơn trước" });
    }
    await forward(res, readerEndpoint("read"), {
      method: "POST",
      headers: { "content-type": req.headers["content-type"] },
      body: req.body,
    });
  } catch (error) {
    next(error);
  }
});

// POST /api/rules: spoken or typed split description -> validated split rules.
readerRouter.post("/rules", async (req, res, next) => {
  try {
    await forward(res, readerEndpoint("rules"), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(req.body ?? {}),
    });
  } catch (error) {
    next(error);
  }
});
