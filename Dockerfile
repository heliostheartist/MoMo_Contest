# Một container: backend Node (cổng 3000) + bộ đọc hóa đơn DS1 Python (127.0.0.1:8100).
# Nền Python, chép node từ image Node: venv chép giữa hai image khác nhau sẽ trỏ sai python.
FROM node:22-bookworm-slim AS backend-deps

WORKDIR /app/backend
COPY backend/package.json backend/package-lock.json* ./
RUN npm ci --omit=dev 2>/dev/null || npm install --omit=dev

FROM python:3.12-slim-bookworm

COPY --from=backend-deps /usr/local/bin/node /usr/local/bin/node
COPY reader/requirements-runtime.txt /tmp/requirements-runtime.txt
RUN pip install --no-cache-dir -r /tmp/requirements-runtime.txt && rm /tmp/requirements-runtime.txt

WORKDIR /app
COPY --from=backend-deps /app/backend/node_modules ./backend/node_modules
COPY backend/package.json ./backend/
COPY backend/src ./backend/src
COPY schemas ./schemas
COPY frontend/public ./frontend/public
COPY reader/receipt ./reader/receipt

WORKDIR /app/backend

ENV NODE_ENV=production
ENV PORT=3000
ENV RECEIPT_READER_URL=http://127.0.0.1:8100/read

EXPOSE 3000

CMD ["sh", "-c", "cd /app/reader && python -m uvicorn receipt.api:app --host 127.0.0.1 --port 8100 & cd /app/backend && exec node src/index.js"]
