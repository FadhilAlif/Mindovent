# Stage 1: Build TailwindCSS static assets
FROM node:22-alpine AS css-builder
WORKDIR /build
COPY package.json tailwind.config.js ./
COPY static/src ./static/src
COPY templates ./templates
COPY apps/web ./apps/web
RUN npm install --no-audit --no-fund && npm run build:css

# Stage 2: Python Django runtime
FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .
COPY --from=css-builder /build/static/css/output.css ./static/css/output.css

RUN chmod +x /app/docker/entrypoint.sh \
    && addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    && mkdir -p /app/staticfiles \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60"]
