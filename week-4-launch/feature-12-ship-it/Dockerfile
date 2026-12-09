# Build context: repository root. Both Dockerfiles deploy the completed starter.
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir --upgrade pip && \
    /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim AS runtime
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VECTOR_DB_PATH=/data/chroma
WORKDIR /app
COPY shared/ ./shared/
COPY ui/ ./ui/
COPY week-4-launch/feature-12-ship-it/starter/app/main.py ./week-4-launch/feature-12-ship-it/starter/app/main.py
COPY week-4-launch/feature-12-ship-it/tests/eval_cases_example.json ./week-4-launch/feature-12-ship-it/tests/eval_cases_example.json
RUN useradd --create-home --uid 10001 appuser && \
    mkdir -p /data/chroma /data/uploads && chown -R appuser /app /data
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5).close()"
CMD ["uvicorn", "main:app", "--app-dir", "week-4-launch/feature-12-ship-it/starter/app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
