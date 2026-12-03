FROM python:3.12-slim AS reader-deps

WORKDIR /build
COPY reader/requirements-runtime.txt ./requirements-runtime.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements-runtime.txt

FROM node:22-bookworm-slim

COPY --from=reader-deps /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Copy package files first for better caching
COPY backend/package.json backend/package-lock.json* ./backend/
WORKDIR /app/backend
RUN npm ci --omit=dev 2>/dev/null || npm install --omit=dev

# Copy source code
WORKDIR /app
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
