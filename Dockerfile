# ── Base image ──────────────────────────────────────────────────────────────
FROM python:3.9-slim

# ── Metadata ─────────────────────────────────────────────────────────────────
LABEL maintainer="mlops-task" \
      description="MLOps rolling-mean signal pipeline"

# ── Working directory ────────────────────────────────────────────────────────
WORKDIR /app

# ── Install Python dependencies (cached layer) ────────────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Copy source + data ────────────────────────────────────────────────────────
COPY run.py       .
COPY config.yaml  .
COPY data.csv     .

# ── Run the pipeline; outputs are written inside the container ────────────────
CMD ["python", "run.py", \
     "--input",    "data.csv", \
     "--config",   "config.yaml", \
     "--output",   "metrics.json", \
     "--log-file", "run.log"]
