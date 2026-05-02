# MLOps Signal Pipeline — Technical Assessment

A minimal, production-style batch job that computes a rolling-mean signal over
OHLCV data and emits structured metrics + structured logs. Built to demonstrate
**reproducibility**, **observability**, and **deployment readiness**.

---

## Project structure

```
mlops-task/
├── run.py           # Main pipeline script
├── config.yaml      # Hyper-parameters (seed, window, version)
├── data.csv         # 10 000-row OHLCV dataset
├── requirements.txt # Pinned Python dependencies
├── Dockerfile       # Single-stage Docker image
├── metrics.json     # Sample output from a successful run
├── run.log          # Sample log from a successful run
└── README.md
```

---

## Local run

### Prerequisites

- Python 3.9 or later
- pip

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run

```bash
python run.py \
  --input    data.csv \
  --config   config.yaml \
  --output   metrics.json \
  --log-file run.log
```

All four flags are **required** — no hard-coded paths exist in the code.

After a successful run you will find:

| File           | Contents                              |
|----------------|---------------------------------------|
| `metrics.json` | Machine-readable metrics (see below)  |
| `run.log`      | Structured timestamped log            |

---

## Docker build & run

```bash
# Build
docker build -t mlops-task .

# Run (prints metrics JSON to stdout, exits 0 on success)
docker run --rm mlops-task
```

The container bundles `data.csv` and `config.yaml`, runs the pipeline, writes
`metrics.json` and `run.log` inside the container, and prints the final JSON
to stdout.

To extract the output files after the run:

```bash
# Run with a named container, then copy files out
docker run --name mlops-run mlops-task
docker cp mlops-run:/app/metrics.json .
docker cp mlops-run:/app/run.log .
docker rm mlops-run
```

---

## Configuration (`config.yaml`)

| Key       | Type    | Description                                  |
|-----------|---------|----------------------------------------------|
| `seed`    | integer | NumPy random seed for reproducibility        |
| `window`  | integer | Rolling-mean window (number of rows)         |
| `version` | string  | Pipeline version tag included in metrics     |

---

## Signal logic

1. **Rolling mean** — computed on `close` with `min_periods=window`.  
   The first `window - 1` rows yield `NaN` (warm-up period) and are
   **excluded** from signal computation and metrics.
2. **Binary signal**  
   `signal = 1` if `close > rolling_mean`, else `signal = 0`.

---

## Example `metrics.json` (success)

```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4989,
  "latency_ms": 19,
  "seed": 42,
  "status": "success"
}
```

> **Note on `rows_processed`:** with `window=5`, the first 4 rows are the
> warm-up period. These rows are included in the total count (`rows_processed = 10000`) 
> and are assigned a signal of `0` because there is not yet enough data for a crossover.

## Error `metrics.json` (example)

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Required column 'close' not found. Available columns: ['open', 'high']"
}
```

---

## Exit codes

| Code | Meaning                              |
|------|--------------------------------------|
| `0`  | Success                              |
| `1`  | Handled error (IO / validation)      |
| `2`  | Unexpected / unhandled exception     |

---

## Reproducibility

Running the pipeline twice with the same `config.yaml` always produces
identical `metrics.json` output — the seed is set at startup and all
computations are deterministic (rolling mean, boolean comparison).

---

## Validation handled

| Scenario                          | Behaviour                          |
|-----------------------------------|------------------------------------|
| Missing input file                | Error metrics written, exit 1      |
| Invalid / non-parseable CSV       | Error metrics written, exit 1      |
| Empty CSV                         | Error metrics written, exit 1      |
| Missing `close` column            | Error metrics written, exit 1      |
| Missing config file               | Error metrics written, exit 1      |
| Invalid YAML                      | Error metrics written, exit 1      |
| Missing required config fields    | Error metrics written, exit 1      |
| Wrong types in config             | Error metrics written, exit 1      |
