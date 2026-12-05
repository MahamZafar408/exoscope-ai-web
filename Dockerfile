# Container for any Docker host (Render, Cloud Run, etc.). Serves the React web app (FastAPI).
# The port comes from the PORT environment variable (set by Render); it defaults to 7860 locally.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app:/app/src:/app/app \
    EXOSCOPE_CACHE_DIR=/app/data/cache \
    OMP_NUM_THREADS=1

# non-root user (uid 1000)
RUN useradd -m -u 1000 appuser
WORKDIR /app

COPY requirements.txt ./
# requirements.txt already points pip at the CPU-only torch wheel index
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY --chown=appuser:appuser . .
RUN mkdir -p /app/data/cache /app/data/koi && chown -R appuser:appuser /app/data
USER appuser

EXPOSE 7860
# frontend/dist is committed (pre-built), so no Node is needed here.
# To serve the Streamlit UI instead, override the command:
#   docker run -p 7860:7860 exoscope-ai streamlit run app/streamlit_app.py \
#     --server.port=7860 --server.address=0.0.0.0 --server.headless=true
CMD ["sh", "-c", "python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-7860}"]