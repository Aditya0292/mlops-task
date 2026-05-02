# MLOps Batch Pipeline: Signal Processing Assessment

## Overview
This repository contains a deterministic batch processing pipeline designed for high-frequency trading data analysis. The system implements a rolling-mean crossover signal logic on OHLCV (Open, High, High, Low, Close, Volume) datasets. The implementation prioritizes reproducibility, structured logging, and containerized deployment.

## Technical Specifications
- **Core Logic**: Vectorized rolling mean computation using Pandas with configurable lookback windows.
- **Signal Definition**: Binary crossover signal ($signal_t = 1$ if $close_t > \mu_{rolling}$, else $0$).
- **Reproducibility**: Global state managed via a seeded PRNG (NumPy) specified in the YAML configuration.
- **Containerization**: Single-stage Docker implementation targeting `python:3.9-slim` for minimal image footprint.

## Project Structure
```text
mlops-task/
├── run.py              # Pipeline execution engine
├── config.yaml         # System parameters and versioning
├── data.csv            # OHLCV source dataset (10k rows)
├── requirements.txt    # Pinned Python dependencies
├── Dockerfile          # Container specification
├── Makefile            # Operational automation
├── metrics.json        # Machine-readable performance metrics
└── run.log             # Structured execution telemetry
```

## Operation Manual

### Local Execution
The pipeline requires a Python 3.9+ environment. Dependencies are managed via `requirements.txt`.

```bash
# Environment setup
make install

# Execute pipeline via CLI
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

### Containerized Execution
The system is fully containerized to ensure environment parity and ease of deployment.

```bash
# Build container image
docker build -t mlops-task .

# Execute containerized pipeline
docker run --rm mlops-task
```

## Configuration Schema
System parameters are defined in `config.yaml`:
- `seed`: Integer value for deterministic PRNG initialization.
- `window`: Integer value specifying the rolling lookback period.
- `version`: Semantic versioning string for pipeline lineage tracking.

## Signal Processing & Metrics
The pipeline implements the following logic for the signal generation phase:
- **Warm-up Handling**: The initial rows within the `window` size are processed with a default signal of `0`.
- **Metrics Aggregation**:
    - `rows_processed`: Cardinality of the processed dataset.
    - `signal_rate`: Arithmetic mean of the generated binary signals.
    - `latency_ms`: Total execution time from initialization to persistence.

## Sample Output

### metrics.json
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

## Error Handling & Monitoring
The system implements a robust error-handling layer. In the event of a validation failure (e.g., missing columns, IO errors), the pipeline exits with a non-zero status code and persists an error metrics payload for automated monitoring systems.
