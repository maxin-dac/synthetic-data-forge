"""Synthetic Data Forge - seeded synthetic data generation.

Generates rows that respect a data-contract-studio contract: types,
min/max bounds, length bounds, named patterns (email, uuid, phone, postal
code, ISO dates, URL), allowed values, uniqueness / primary keys, null
rates, referential constraints and conditional-required business rules.

Everything is driven by one seed: the same seed always produces the same
dataset (reproducible demos and regression-safe test fixtures).
"""
from __future__ import annotations

import uuid as uuidlib
from typing import Any

import numpy as np
import pandas as pd

from .contract_loader import PATTERNS


_WORDS = ["alpha", "beta", "gamma", "delta", "omega", "kappa", "sigma", "zeta",
          "nova", "orbit", "quark", "flux", "helio", "lumen", "vertex", "pulse"]
_DOMAINS = ["example.org", "example.net", "example.com", "test.dev", "demo.io"]


def _rng_int(rng: np.random.Generator, lo: int, hi: int) -> int:
    """Uniform integer in [lo, hi] with a safe default when bounds are absent."""
    if lo is None and hi is None:
        return int(rng.integers(1, 1_000_000))
    if lo is None:
        return int(rng.integers(hi - 1000, hi + 1))
    if hi is None:
        return int(rng.integers(lo, lo + 1000))
    if hi <= lo:
        return int(lo)
    return int(rng.integers(lo, hi))


def _gen_email(rng: np.random.Generator, i: int) -> str:
    return f"{rng.choice(_WORDS)}{i}@{rng.choice(_DOMAINS)}"


def _gen_uuid(rng: np.random.Generator, i: int) -> str:
    return str(uuidlib.UUID(int=int(rng.integers(0, 2**63)) * 4 + (i % 4), version=4))


def _gen_phone(rng: np.random.Generator, i: int) -> str:
    return f"+33{int(rng.integers(1, 10))}{int(rng.integers(10000000, 99999999))}"


def _gen_postal(rng: np.random.Generator, i: int) -> str:
    return f"{int(rng.integers(1000, 96000)):05d}"


def _gen_url(rng: np.random.Generator, i: int) -> str:
    return f"https://www.{rng.choice(_WORDS)}.com/{rng.choice(_WORDS)}{i}"


def _gen_word(rng: np.random.Generator, i: int, min_len: int, max_len: int) -> str:
    base = f"{rng.choice(_WORDS)}{i}"
    if len(base) < min_len:
        base = (base + "-" + base)[: max(min_len, 1)]
    if max_len and len(base) > max_len:
        base = base[:max_len]
    return base


_PATTERN_GENERATORS = {
    "email": _gen_email,
    "uuid": _gen_uuid,
    "phone_e164": _gen_phone,
    "postal_code_fr": _gen_postal,
    "url": _gen_url,
}


def _generate_patterned(
    pattern: str, rng: np.random.Generator, i: int, unique: bool
) -> str | None:
    """Generate a value for a named pattern, or None when unsupported."""
    if pattern in _PATTERN_GENERATORS:
        return _PATTERN_GENERATORS[pattern](rng, i)
    if pattern == "date_iso":
        return str(pd.Timestamp("2024-01-01") + pd.Timedelta(days=int(rng.integers(0, 365))))
    if pattern == "datetime_iso":
        ts = pd.Timestamp("2024-01-01") + pd.Timedelta(days=int(rng.integers(0, 365)))
        return f"{ts.date()}T{int(rng.integers(0, 24)):02d}:{int(rng.integers(0, 60)):02d}:00"
    if pattern == "boolean_like":
        return str(bool(rng.integers(0, 2))).lower()
    # unknown custom regex: unsupported (the loader already warns)
    return None


def _generate_column(
    col: dict[str, Any],
    n_rows: int,
    rng: np.random.Generator,
    warnings: list[str],
) -> pd.Series:
    name = col.get("name", "col")
    col_type = col.get("type", "string")
    constraints = col.get("constraints", {}) or {}
    unique = bool(col.get("unique") or col.get("primary_key"))
    pattern = constraints.get("pattern")
    allowed = constraints.get("allowed_values")
    min_len = int(constraints.get("min_length") or 0)
    max_len = int(constraints.get("max_length") or 0)

    if allowed:
        allowed = list(allowed)
        if unique:
            if len(allowed) < n_rows:
                warnings.append(
                    f"column '{name}': unique requested but allowed_values has "
                    f"{len(allowed)} values for {n_rows} rows - uniqueness capped"
                )
            values = (allowed * ((n_rows // max(len(allowed), 1)) + 1))[:n_rows]
            return pd.Series(values, name=name)
        return pd.Series(rng.choice(allowed, size=n_rows), name=name)

    values: list[Any] = []
    if col_type == "integer":
        lo = constraints.get("minimum")
        hi = constraints.get("maximum")
        if unique:
            lo = int(lo) if lo is not None else 1
            hi = int(hi) if hi is not None else lo + n_rows - 1
            if hi - lo + 1 < n_rows:
                warnings.append(
                    f"column '{name}': unique requested but [{lo}, {hi}] "
                    f"cannot hold {n_rows} distinct integers"
                )
            step = max(1, (hi - lo + 1) // max(n_rows, 1))
            values = [lo + (i * step) % max(hi - lo + 1, 1) for i in range(n_rows)]
        else:
            values = [_rng_int(rng, lo, hi) for _ in range(n_rows)]

    elif col_type == "float":
        lo = constraints.get("minimum")
        hi = constraints.get("maximum")
        lo_f = float(lo) if lo is not None else 0.0
        hi_f = float(hi) if hi is not None else lo_f + 1000.0
        if hi_f <= lo_f:
            hi_f = lo_f + 1.0
        values = [round(float(rng.uniform(lo_f, hi_f)), 4) for _ in range(n_rows)]

    elif col_type == "boolean":
        values = [bool(int(rng.integers(0, 2))) for _ in range(n_rows)]

    elif col_type in {"date", "datetime"}:
        lo = constraints.get("minimum")
        hi = constraints.get("maximum")
        try:
            lo_ts = pd.Timestamp(str(lo)) if lo is not None else pd.Timestamp("2020-01-01")
            hi_ts = pd.Timestamp(str(hi)) if hi is not None else pd.Timestamp("2025-12-31")
        except Exception:
            lo_ts, hi_ts = pd.Timestamp("2020-01-01"), pd.Timestamp("2025-12-31")
        if hi_ts <= lo_ts:
            hi_ts = lo_ts + pd.Timedelta(days=365)
        span_days = max(int((hi_ts - lo_ts).days), 1)
        offsets = rng.integers(0, span_days, size=n_rows)
        seconds = rng.integers(0, 86400, size=n_rows)
        for idx in range(n_rows):
            ts = lo_ts + pd.Timedelta(days=int(offsets[idx]), seconds=int(seconds[idx]))
            values.append(ts.date().isoformat() if col_type == "date" else ts.isoformat())

    else:  # string / categorical / unknown
        if pattern:
            generated = [
                _generate_patterned(str(pattern), rng, i, unique) for i in range(n_rows)
            ]
            if any(v is None for v in generated):
                warnings.append(
                    f"column '{name}': pattern '{pattern}' cannot be generated - "
                    f"plain strings used instead"
                )
            values = [v if v is not None else _gen_word(rng, i, min_len, max_len)
                      for i, v in enumerate(generated)]
        else:
            values = [_gen_word(rng, i, min_len, max_len) for i in range(n_rows)]

    return pd.Series(values, name=name)


def _apply_nulls(
    series: pd.Series,
    col: dict[str, Any],
    null_thresholds: dict[str, float],
    rng: np.random.Generator,
    warnings: list[str],
) -> pd.Series:
    name = col.get("name", "col")
    required = bool(col.get("required", not col.get("nullable", True)))
    if required:
        return series

    threshold = float(null_thresholds.get(name, 0.0))
    if threshold <= 0:
        return series

    n = len(series)
    n_nulls = int(rng.binomial(n, min(threshold, 1.0)))
    if n_nulls <= 0:
        return series
    idx = rng.choice(n, size=n_nulls, replace=False)
    out = series.copy()
    out.iloc[idx] = None
    return out


def generate_dataframe(
    contract: dict[str, Any],
    n_rows: int = 200,
    seed: int = 42,
) -> tuple[pd.DataFrame, list[str]]:
    """Generate a synthetic dataset honoring the contract. Returns (df, warnings)."""
    rng = np.random.default_rng(seed)
    warnings: list[str] = []
    columns_spec = [
        c for c in contract.get("columns", []) if isinstance(c, dict) and c.get("name")
    ]
    if not columns_spec:
        raise ValueError("Contract has no columns")

    n_rows = max(1, int(n_rows))
    data: dict[str, pd.Series] = {}
    null_thresholds = contract.get("null_thresholds", {}) or {}

    for col in columns_spec:
        series = _generate_column(col, n_rows, rng, warnings)
        data[str(col["name"])] = _apply_nulls(series, col, null_thresholds, rng, warnings)

    df = pd.DataFrame(data)

    # Referential constraints: sample from the reference list
    for ref in contract.get("referential_constraints", []) or []:
        if not isinstance(ref, dict):
            continue
        col_name = ref.get("column")
        reference = ref.get("reference", []) or []
        if col_name and col_name in df.columns and reference:
            df[col_name] = rng.choice(
                [str(v) for v in reference], size=len(df)
            )

    # Business rules: conditional_required
    for rule in contract.get("business_rules", []) or []:
        if not isinstance(rule, dict):
            continue
        if rule.get("type") != "conditional_required":
            continue
        trigger_col = rule.get("trigger_column")
        trigger_val = rule.get("trigger_value")
        required_col = rule.get("required_column")
        if (
            trigger_col in df.columns
            and required_col in df.columns
            and trigger_val is not None
        ):
            mask = df[trigger_col].astype(str).str.strip().str.lower() == str(trigger_val).strip().lower()
            df.loc[mask & df[required_col].isna(), required_col] = (
                df[required_col].dropna().iloc[0] if df[required_col].notna().any() else "filled"
            )

    return df, warnings
