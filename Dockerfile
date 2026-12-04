# ConnectWave Retention Desk: the API and web app in one container.
# Build:  docker build -t retention-desk .
# Run:    docker run --rm -p 8000:8000 --env-file .env retention-desk
FROM python:3.11-slim

# Don't write .pyc files; show logs straight away
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KMP_DUPLICATE_LIB_OK=TRUE \
    OMP_NUM_THREADS=1

WORKDIR /app

# 1. Install libraries first. Docker caches this layer, so code changes don't reinstall everything.
COPY requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

# 2. Copy only what the app needs to run (see .dockerignore for what's left out)
COPY src/ src/
COPY app/ app/
COPY models/ models/
COPY policies/ policies/
COPY reports/call_list_with_reasons.csv reports/
COPY data/processed/telco_clean.csv data/processed/

# 3. Run as a normal user, not root (safer)
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# 0.0.0.0 = accept connections from outside the container (127.0.0.1 would only allow the container itself)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
