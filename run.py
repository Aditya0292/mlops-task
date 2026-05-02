"""
MLOps Batch Job: Rolling-Mean Signal Pipeline
==============================================
Loads OHLCV data, computes a rolling mean on `close`, generates a binary
signal, and writes structured metrics JSON + a detailed log file.

Usage:
    python run.py --input data.csv --config config.yaml \
                  --output metrics.json --log-file run.log
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="MLOps rolling-mean signal pipeline"
    )
    parser.add_argument("--input",    required=True,  help="Path to input CSV (OHLCV)")
    parser.add_argument("--config",   required=True,  help="Path to YAML config file")
    parser.add_argument("--output",   required=True,  help="Path for output metrics JSON")
    parser.add_argument("--log-file", required=True,  dest="log_file",
                        help="Path for detailed log file")
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def setup_logging(log_file: str) -> logging.Logger:
    """Configure root logger to write to both file and stdout."""
    logger = logging.getLogger("mlops")
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S"
    )

    # File handler – full detail
    fh = logging.FileHandler(log_file, mode="w", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)

    # Console handler – INFO and above
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger


# ---------------------------------------------------------------------------
# Config loading + validation
# ---------------------------------------------------------------------------

REQUIRED_CONFIG_FIELDS = {"seed", "window", "version"}


def load_config(config_path: str, logger: logging.Logger) -> dict:
    """Parse YAML config and validate required fields."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    logger.info("Loading config from: %s", config_path)
    with open(path, "r", encoding="utf-8") as fh:
        try:
            cfg = yaml.safe_load(fh)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML in config: {exc}") from exc

    if not isinstance(cfg, dict):
        raise ValueError("Config must be a YAML mapping (key: value) at the top level.")

    missing = REQUIRED_CONFIG_FIELDS - cfg.keys()
    if missing:
        raise ValueError(f"Config missing required fields: {sorted(missing)}")

    # Type checks
    if not isinstance(cfg["seed"], int):
        raise ValueError(f"Config 'seed' must be an integer, got: {type(cfg['seed']).__name__}")
    if not isinstance(cfg["window"], int) or cfg["window"] < 1:
        raise ValueError(f"Config 'window' must be a positive integer, got: {cfg['window']}")
    if not isinstance(cfg["version"], str) or not cfg["version"].strip():
        raise ValueError("Config 'version' must be a non-empty string.")

    logger.info(
        "Config validated — seed=%d | window=%d | version=%s",
        cfg["seed"], cfg["window"], cfg["version"]
    )
    return cfg


# ---------------------------------------------------------------------------
# Dataset loading + validation
# ---------------------------------------------------------------------------

def load_dataset(input_path: str, logger: logging.Logger) -> pd.DataFrame:
    """Read CSV and validate it has the required `close` column."""
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    logger.info("Loading dataset from: %s", input_path)
    try:
        df = pd.read_csv(path)
    except Exception as exc:
        raise ValueError(f"Failed to parse CSV: {exc}") from exc

    if df.empty:
        raise ValueError("Input CSV is empty (zero rows).")

    if "close" not in df.columns:
        raise ValueError(
            f"Required column 'close' not found. "
            f"Available columns: {list(df.columns)}"
        )

    # Ensure close is numeric
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    n_nan = df["close"].isna().sum()
    if n_nan > 0:
        logger.warning("Found %d non-numeric value(s) in 'close' — they will be NaN.", n_nan)

    logger.info("Dataset loaded — rows=%d | columns=%s", len(df), list(df.columns))
    return df


# ---------------------------------------------------------------------------
# Core processing
# ---------------------------------------------------------------------------

def compute_rolling_mean(df: pd.DataFrame, window: int, logger: logging.Logger) -> pd.DataFrame:
    """
    Compute rolling mean of `close` with the given window.

    NaN-handling policy
    -------------------
    The first (window - 1) rows produce NaN because there are not yet
    enough observations to fill the window.  These rows are kept in the
    DataFrame but are EXCLUDED from signal computation and from
    rows_processed / signal_rate metrics.  This makes the pipeline
    deterministic regardless of the window size.
    """
    logger.info("Computing rolling mean — window=%d", window)
    df = df.copy()
    df["rolling_mean"] = df["close"].rolling(window=window, min_periods=window).mean()

    n_nan = df["rolling_mean"].isna().sum()
    logger.debug(
        "Rolling mean computed — NaN rows (warm-up period): %d | valid rows: %d",
        n_nan, len(df) - n_nan
    )
    return df


def generate_signal(df: pd.DataFrame, logger: logging.Logger) -> pd.DataFrame:
    """
    Generate binary trading signal.

    signal = 1  if close > rolling_mean
    signal = 0  otherwise (including warm-up period where rolling_mean is NaN)
    """
    logger.info("Generating binary signal (close > rolling_mean → 1, else → 0)")
    df = df.copy()
    
    # NaNs in rolling_mean will result in False for the comparison,
    # which we then cast to 0.0 (float) to maintain consistency.
    df["signal"] = (df["close"] > df["rolling_mean"]).astype(float)
    
    logger.debug(
        "Signal generation complete — total rows=%d | signal_1=%d | signal_0=%d",
        len(df),
        int((df["signal"] == 1).sum()),
        int((df["signal"] == 0).sum()),
    )
    return df


# ---------------------------------------------------------------------------
# Metrics computation
# ---------------------------------------------------------------------------

def compute_metrics(df: pd.DataFrame, cfg: dict, latency_ms: float) -> dict:
    """Build the success metrics payload."""
    rows_processed = int(len(df))
    signal_rate = float(round(df["signal"].mean(), 4))

    return {
        "version": cfg["version"],
        "rows_processed": rows_processed,
        "metric": "signal_rate",
        "value": signal_rate,
        "latency_ms": int(round(latency_ms)),
        "seed": cfg["seed"],
        "status": "success",
    }


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def write_metrics(metrics: dict, output_path: str, logger: logging.Logger) -> None:
    """Write metrics dict to JSON file and echo to stdout."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
    logger.info("Metrics written to: %s", output_path)

    # Always print final JSON to stdout for Docker log capture
    print(json.dumps(metrics, indent=2))


def write_error_metrics(
    version: str,
    error_message: str,
    output_path: str,
    logger: logging.Logger,
) -> None:
    """Write an error metrics payload; must be called even on failure."""
    payload = {
        "version": version,
        "status": "error",
        "error_message": error_message,
    }
    try:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        logger.error("Error metrics written to: %s", output_path)
    except Exception as write_exc:
        logger.critical("Could not write error metrics: %s", write_exc)
    print(json.dumps(payload, indent=2))


# ---------------------------------------------------------------------------
# Main entry-point
# ---------------------------------------------------------------------------

def main() -> int:
    """
    Returns
    -------
    int
        0 on success, 1 on any handled error, 2 on unexpected failure.
    """
    args = parse_args()
    logger = setup_logging(args.log_file)

    start_ts = time.perf_counter()
    logger.info("=" * 60)
    logger.info("MLOps signal pipeline — JOB START")
    logger.info("  input  : %s", args.input)
    logger.info("  config : %s", args.config)
    logger.info("  output : %s", args.output)
    logger.info("  log    : %s", args.log_file)
    logger.info("=" * 60)

    # Default version for error payloads before config is loaded
    version = "unknown"

    try:
        # ── Step 1: Config ──────────────────────────────────────────────────
        cfg = load_config(args.config, logger)
        version = cfg["version"]

        # ── Step 2: Seed ────────────────────────────────────────────────────
        np.random.seed(cfg["seed"])
        logger.info("NumPy random seed set to %d", cfg["seed"])

        # ── Step 3: Dataset ─────────────────────────────────────────────────
        df = load_dataset(args.input, logger)

        # ── Step 4: Rolling mean ─────────────────────────────────────────────
        df = compute_rolling_mean(df, cfg["window"], logger)

        # ── Step 5: Signal ───────────────────────────────────────────────────
        df = generate_signal(df, logger)

        # ── Step 6: Metrics ──────────────────────────────────────────────────
        latency_ms = (time.perf_counter() - start_ts) * 1000
        metrics = compute_metrics(df, cfg, latency_ms)

        logger.info(
            "Metrics summary — rows_processed=%d | signal_rate=%.4f | latency_ms=%d",
            metrics["rows_processed"],
            metrics["value"],
            metrics["latency_ms"],
        )

        write_metrics(metrics, args.output, logger)

        logger.info("=" * 60)
        logger.info("MLOps signal pipeline — JOB END | status=success")
        logger.info("=" * 60)
        return 0

    except (FileNotFoundError, ValueError) as exc:
        logger.error("Validation / IO error: %s", exc)
        write_error_metrics(version, str(exc), args.output, logger)
        logger.info("=" * 60)
        logger.info("MLOps signal pipeline — JOB END | status=error")
        logger.info("=" * 60)
        return 1

    except Exception as exc:  # pylint: disable=broad-except
        logger.critical("Unexpected failure: %s", exc, exc_info=True)
        write_error_metrics(version, f"Unexpected error: {exc}", args.output, logger)
        logger.info("=" * 60)
        logger.info("MLOps signal pipeline — JOB END | status=error")
        logger.info("=" * 60)
        return 2


if __name__ == "__main__":
    sys.exit(main())
