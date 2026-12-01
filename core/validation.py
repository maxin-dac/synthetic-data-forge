"""Synthetic Data Forge - validation of generated data against its contract.

Same rule semantics as the suite's data-contract-studio validator, kept
light for the forge: required/null threshold, type compatibility,
uniqueness, min/max bounds (dates compared as timestamps), length bounds,
named patterns, allowed values, referential constraints and
conditional-required business rules.
"""
from __future__ import annotations

import datetime as dt
import re
from typing import Any

import pandas as pd

from .contract_loader import PATTERNS


def _null_rate(series: pd.Series) -> float:
    return float(series.isna().mean()) if len(series) else 0.0


def _check_column(
    df: pd.DataFrame, col: dict[str, Any], null_thresholds: dict[str, float], results: list[dict]
) -> None:
    name = str(col.get("name"))
    if name not in df.columns:
        results.append({"column": name, "rule": "existence", "status": "fail",
                        "message": "column missing"})
        return

    series = df[name]
    col_type = col.get("type", "string")
    constraints = col.get("constraints", {}) or {}
    required = bool(col.get("required", not col.get("nullable", True)))
    threshold = float(null_thresholds.get(name, 0.0 if required else 1.0))

    if required and series.isna().any():
        results.append({"column": name, "rule": "required", "status": "fail",
                        "message": f"{int(series.isna().sum())} null values in required column"})
    elif _null_rate(series) > threshold:
        results.append({"column": name, "rule": "null_threshold", "status": "fail",
                        "message": f"null rate {_null_rate(series):.2%} > {threshold:.2%}"})
    else:
        results.append({"column": name, "rule": "nullability", "status": "pass", "message": ""})

    values = series.dropna()
    if len(values):
        if col_type == "integer":
            num = pd.to_numeric(values, errors="coerce")
            ok = num.notna() & ((num - num.round()).abs() < 1e-9)
            if not ok.all():
                results.append({"column": name, "rule": "type", "status": "fail",
                                "message": f"{int((~ok).sum())} non-integer values"})
        elif col_type == "float":
            if pd.to_numeric(values, errors="coerce").isna().any():
                results.append({"column": name, "rule": "type", "status": "fail",
                                "message": "non-numeric values"})
        elif col_type in {"date", "datetime"}:
            if pd.to_datetime(values, errors="coerce", format="mixed").isna().any():
                results.append({"column": name, "rule": "type", "status": "fail",
                                "message": "unparsable date values"})

    if col.get("unique") or col.get("primary_key"):
        if values.duplicated().any():
            results.append({"column": name, "rule": "unique", "status": "fail",
                            "message": f"{int(values.duplicated(keep=False).sum())} duplicated values"})

    if ("minimum" in constraints or "maximum" in constraints) and len(values):
        if col_type in {"date", "datetime"}:
            # bounds arrive as ISO strings: compare as timestamps, never float()
            parsed = pd.to_datetime(values, errors="coerce", format="mixed")
            bad = pd.Series(False, index=values.index)
            if "minimum" in constraints:
                min_ts = pd.to_datetime(str(constraints["minimum"]), errors="coerce")
                if min_ts is not pd.NaT:
                    bad = bad | (parsed.notna() & (parsed < min_ts))
            if "maximum" in constraints:
                max_ts = pd.to_datetime(str(constraints["maximum"]), errors="coerce")
                if max_ts is not pd.NaT:
                    bad = bad | (parsed.notna() & (parsed > max_ts))
            if int(bad.sum()):
                results.append({"column": name, "rule": "range", "status": "fail",
                                "message": f"{int(bad.sum())} values out of date bounds"})
        else:
            num = pd.to_numeric(values, errors="coerce")
            bad = pd.Series(False, index=values.index)
            if "minimum" in constraints and num.notna().any():
                bad = bad | (num.notna() & (num < float(constraints["minimum"])))
            if "maximum" in constraints and num.notna().any():
                bad = bad | (num.notna() & (num > float(constraints["maximum"])))
            if int(bad.sum()):
                results.append({"column": name, "rule": "range", "status": "fail",
                                "message": f"{int(bad.sum())} values out of bounds"})

    if ("min_length" in constraints or "max_length" in constraints) and len(values):
        lengths = values.astype(str).str.len()
        bad = pd.Series(False, index=values.index)
        if "min_length" in constraints:
            bad = bad | (lengths < int(constraints["min_length"]))
        if "max_length" in constraints:
            bad = bad | (lengths > int(constraints["max_length"]))
        if int(bad.sum()):
            results.append({"column": name, "rule": "length", "status": "fail",
                            "message": f"{int(bad.sum())} values out of length bounds"})

    pattern = constraints.get("pattern")
    if pattern is not None and len(values):
        regex = PATTERNS.get(str(pattern))
        if regex is None:
            results.append({"column": name, "rule": "pattern", "status": "warning",
                            "message": f"unknown pattern '{pattern}' - skipped"})
        else:
            strings = values.astype(str)
            bad = ~strings.map(lambda x: bool(regex.fullmatch(x)))
            if int(bad.sum()):
                results.append({"column": name, "rule": "pattern", "status": "fail",
                                "message": f"{int(bad.sum())} values violate pattern '{pattern}'"})

    allowed = constraints.get("allowed_values")
    if allowed is not None and len(values):
        allowed_set = {str(v) for v in allowed}
        bad = ~values.astype(str).isin(allowed_set)
        if int(bad.sum()):
            results.append({"column": name, "rule": "allowed_values", "status": "fail",
                            "message": f"{int(bad.sum())} values outside allowed set"})


def validate_against_contract(df: pd.DataFrame, contract: dict[str, Any]) -> dict[str, Any]:
    """Validate a (generated or real) dataframe against a contract."""
    results: list[dict[str, Any]] = []
    null_thresholds = contract.get("null_thresholds", {}) or {}

    for col in contract.get("columns", []) or []:
        if isinstance(col, dict) and col.get("name"):
            _check_column(df, col, null_thresholds, results)

    for ref in contract.get("referential_constraints", []) or []:
        if not isinstance(ref, dict):
            continue
        col_name = ref.get("column")
        reference = ref.get("reference", []) or []
        if not col_name or col_name not in df.columns:
            results.append({"column": col_name, "rule": "referential", "status": "fail",
                            "message": "reference targets missing column"})
            continue
        if not reference:
            results.append({"column": col_name, "rule": "referential", "status": "warning",
                            "message": "empty reference list - constraint skipped"})
            continue
        allowed = {str(v) for v in reference}
        bad = ~df[col_name].dropna().astype(str).isin(allowed)
        if int(bad.sum()):
            results.append({"column": col_name, "rule": "referential", "status": "fail",
                            "message": f"{int(bad.sum())} values outside reference list"})

    for idx, rule in enumerate(contract.get("business_rules", []) or []):
        if not isinstance(rule, dict) or rule.get("type") != "conditional_required":
            continue
        trigger_col = rule.get("trigger_column")
        trigger_val = rule.get("trigger_value")
        required_col = rule.get("required_column")
        if trigger_col not in df.columns or required_col not in df.columns:
            results.append({"column": required_col, "rule": "business_rule", "status": "fail",
                            "message": f"rule {idx} references missing columns"})
            continue
        mask = (
            df[trigger_col].astype(str).str.strip().str.lower()
            == str(trigger_val).strip().lower()
        ) & df[required_col].isna()
        if int(mask.sum()):
            results.append({"column": required_col, "rule": "business_rule", "status": "fail",
                            "message": f"{int(mask.sum())} rows violate conditional-required"})

    passed = sum(1 for r in results if r["status"] == "pass")
    failed = sum(1 for r in results if r["status"] == "fail")
    warnings = sum(1 for r in results if r["status"] == "warning")
    denominator = passed + failed
    score = passed / denominator if denominator else 1.0

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "total_rules": len(results),
        "passed": passed,
        "failed": failed,
        "warnings": warnings,
        "score": round(score, 4),
        "results": results,
    }
