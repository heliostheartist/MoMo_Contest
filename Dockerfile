FROM node:22-alpine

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

WORKDIR /app/backend

ENV NODE_ENV=production
ENV PORT=3000

EXPOSE 3000

CMD ["node", "src/index.js"]
