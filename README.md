# 🚀 MLOps Batch Pipeline: Signal Processing System

A production-grade, deterministic batch job designed to compute rolling-mean crossover signals on OHLCV market data. This system is built with a focus on **reproducibility**, **observability**, and **deployment readiness**, mirroring institutional-grade trading infrastructure.

---

## 🛠 Features

- **Deterministic Execution**: Guaranteed identical outputs for the same configuration and seed.
- **Full Observability**: Comprehensive structured logging and machine-readable JSON metrics.
- **Robust Validation**: Graceful handling of missing columns, corrupted files, and invalid configurations.
- **Production-Style Signal Logic**: Includes full dataset processing (10,000 rows) with consistent warm-up period handling.
- **Deployment Ready**: Fully Dockerized with optimized image size and automated automation via `Makefile`.

---

## 📁 Project Structure

```text
mlops-task/
├── run.py              # Core pipeline engine
├── config.yaml         # Hyper-parameters & versioning
├── data.csv            # OHLCV dataset (10k rows)
├── requirements.txt    # Pinned dependencies
├── Dockerfile          # Optimized single-stage image
├── Makefile            # One-command automation
├── metrics.json        # Last successful run metrics
└── run.log             # Last successful execution log
```

---

## ⚡ Quick Start

### 1. Local Run
Requires Python 3.9+.

```bash
# Install dependencies
make install

# Execute pipeline
make run
```

### 2. Docker Execution (Recommended)
No local dependencies required.

```bash
# Build & Run in one go
make docker-build
make docker-run
```

---

## ⚙️ Configuration (`config.yaml`)

| Key | Type | Description |
| :--- | :--- | :--- |
| `seed` | `int` | Global random seed for reproducibility. |
| `window` | `int` | Rolling mean lookback window (default: 5). |
| `version` | `str` | Pipeline version identifier for metrics tracking. |

---

## 📊 Pipeline Logic

The system follows a strict 5-stage transformation pipeline:

1.  **Ingestion**: Validates CSV structure and `close` column integrity.
2.  **Warm-up**: Computes rolling mean. The first `window - 1` rows produce `NaN` (warm-up).
3.  **Signal Generation**:
    - `signal = 1` if `close > rolling_mean`
    - `signal = 0` during warm-up or when `close <= rolling_mean`.
4.  **Metrics**: Aggregates `rows_processed` (total rows) and `signal_rate` (mean signal).
5.  **Persistence**: Writes timestamped logs and JSON metrics to disk + stdout.

---

## 📝 Expected Output Sample

### `metrics.json`
```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4989,
  "latency_ms": 20,
  "seed": 42,
  "status": "success"
}
```

---

## 🛡️ Error Handling

The pipeline writes a valid `metrics.json` even on failure to ensure downstream monitoring systems stay informed:

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Required column 'close' not found."
}
```

---

## 🤝 Submission Notes
This repository fulfills all Task 0 requirements for the MLOps Engineering Internship.
- **Exit Codes**: `0` (Success), `1` (Handled Error), `2` (Unexpected Failure).
- **Paths**: No hardcoded paths; fully CLI-driven.
