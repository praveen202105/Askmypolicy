# Stage 1: Build Next.js static export
FROM node:22-alpine AS node-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN NEXT_STATIC_EXPORT=1 npm run build

# Stage 2: Install Python dependencies
FROM python:3.14-slim AS py-builder
WORKDIR /deps
COPY requirements.txt .
RUN pip install --no-cache-dir --target=/deps/packages -r requirements.txt

# Stage 3: Runtime
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY --from=py-builder /deps/packages /usr/local/lib/python3.14/site-packages
COPY askmypolicy ./askmypolicy
COPY backend ./backend
COPY --from=node-builder /frontend/out ./frontend/out

EXPOSE 8000

CMD ["sh", "-c", "python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
