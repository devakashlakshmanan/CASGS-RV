# CASGS-RV Industrial Control Platform — Production-Ready Container
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src:/app \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

# Install system dependencies (graphviz for architecture diagram, curl for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    graphviz \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install pinned Python dependencies first for layer caching
COPY requirements.txt ./
RUN python -m pip install --upgrade pip && \
    python -m pip install -r requirements.txt && \
    python -m pip check

# Copy application code, models, datasets, and assets
COPY pyproject.toml app.py README.md CHANGELOG.md ./
COPY .streamlit/ .streamlit/
COPY assets/ assets/
COPY src/ src/
COPY experiments/ experiments/
COPY validation/ validation/
COPY tests/ tests/
COPY scripts/ scripts/
COPY models/ models/
COPY results/ results/
COPY docs/ docs/
COPY demo/ demo/

# Create non-root user and ensure writable directories
RUN useradd --create-home --shell /bin/bash casgs && \
    mkdir -p /app/final_validation && \
    chown -R casgs:casgs /app

USER casgs

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
