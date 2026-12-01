"""Synthetic Data Forge - contract loading and inference.

Contracts follow the exact data-contract-studio format (version 1.0):
columns[name/type/required/nullable/unique/constraints], primary_key,
null_thresholds, referential_constraints, business_rules. A contract can
also be inferred from a sample CSV, closing the loop:
sample -> contract (inferred) -> synthetic data (generated) -> validated.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

import pandas as pd

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"),
    "phone_e164": re.compile(r"^\+?[1-9]\d{7,14}$"),
    "date_iso": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "datetime_iso": re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"),
    "postal_code_fr": re.compile(r"^\d{5}$"),
    "uuid": re.compile(
        r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    ),
    "url": re.compile(r"^https?://", re.IGNORECASE),
    "boolean_like": re.compile(r"^(true|false|yes|no|0|1)$", re.IGNORECASE),
}

KNOWN_TYPES = {"integer", "float", "boolean", "date", "datetime", "string", "categorical"}
KNOWN_PATTERNS = set(PATTERNS)


def load_contract_text(text: str) -> dict[str, Any]:
    """Load a contract from YAML or JSON text (format auto-detected)."""
    stripped = text.strip()
    if not stripped:
        raise ValueError("Empty contract")

    data: Any = None
    if stripped.startswith("{"):
        data = json.loads(stripped)
    else:
        if yaml is None:
            raise ValueError("YAML support unavailable (pyyaml missing)")
        data = yaml.safe_load(stripped)

    if not isinstance(data, dict):
        raise ValueError("Contract must be a mapping")
    return data


def validate_contract_structure(contract: dict[str, Any]) -> list[str]:
    """Light structural validation; returns a list of error strings."""
    errors: list[str] = []
    if "columns" not in contract or not isinstance(contract["columns"], list):
        return ["Missing or invalid 'columns' list"]

    names: list[str] = []
    for idx, col in enumerate(contract["columns"]):
        if not isinstance(col, dict):
            errors.append(f"columns[{idx}] must be a mapping")
            continue
        name = col.get("name")
        if not name:
            errors.append(f"columns[{idx}] is missing 'name'")
            continue
        if name in names:
            errors.append(f"duplicate column name: {name}")
        names.append(str(name))

        col_type = col.get("type", "string")
        if col_type not in KNOWN_TYPES:
            errors.append(f"column '{name}': unknown type '{col_type}'")

        constraints = col.get("constraints", {}) or {}
        pattern = constraints.get("pattern")
        if pattern is not None and pattern not in KNOWN_PATTERNS:
            # unknown pattern names are kept but flagged: the generator will
            # fall back to plain strings and the validator will warn
            errors.append(
                f"column '{name}': unknown pattern '{pattern}' "
                f"(known: {', '.join(sorted(KNOWN_PATTERNS))})"
            )
    return errors


def _detect_pattern(values: pd.Series) -> Optional[str]:
    s = values.dropna().astype(str).str.strip()
    if s.empty:
        return None
    if len(s) > 2000:
        s = s.sample(2000, random_state=42)
    for name, regex in PATTERNS.items():
        if name == "boolean_like":
            continue
        if float(s.map(lambda x: bool(regex.fullmatch(x))).mean()) >= 0.80:
            return name
    return None


def _infer_type(values: pd.Series) -> str:
    s = values.astype(str).str.strip()
    n = len(s)
    if n == 0:
        return "string"

    def rate(mask) -> float:
        return float(mask.sum()) / n

    if rate(s.str.fullmatch(r"(?i)(true|false|yes|no)")) >= 0.95:
        return "boolean"
    if rate(s.str.fullmatch(r"[+-]?\d+")) >= 0.95:
        return "integer"
    if rate(s.str.fullmatch(r"[+-]?(\d+[\.,]\d*|\.\d+)([eE][+-]?\d+)?")) >= 0.95:
        return "float"
    if rate(s.str.contains(r"^\d{4}-\d{2}-\d{2}T", regex=True)) >= 0.60:
        return "datetime"
    if rate(s.str.contains(r"^\d{4}-\d{2}-\d{2}$", regex=True)) >= 0.60:
        return "date"
    if values.nunique() <= max(20, int(n * 0.05)):
        return "categorical"
    return "string"


def infer_contract_from_df(df: pd.DataFrame, name: str = "dataset") -> dict[str, Any]:
    """Infer a data-contract-studio-compatible contract from a sample CSV."""
    columns: list[dict[str, Any]] = []
    null_thresholds: dict[str, float] = {}
    primary_key: list[str] = []

    for column in df.columns:
        values = df[column]
        non_null = values.dropna()
        null_rate = float(values.isna().mean()) if len(values) else 0.0
        dtype = _infer_type(non_null) if len(non_null) else "string"
        pattern = _detect_pattern(non_null) if dtype in {"string", "categorical"} else None
        if pattern in {"date_iso", "datetime_iso"}:
            dtype = "date" if pattern == "date_iso" else "datetime"
            pattern = None
        elif pattern is not None:
            # a strong content pattern (email, uuid, phone...) wins over the
            # low-cardinality guess: 4 distinct emails are still emails
            dtype = "string"

        unique = bool(len(non_null)) and int(non_null.nunique()) == len(non_null)
        required = null_rate <= 0.05

        col: dict[str, Any] = {
            "name": str(column),
            "type": dtype,
            "required": required,
            "nullable": not required,
            "unique": unique,
        }
        constraints: dict[str, Any] = {}

        if dtype in {"integer", "float"} and len(non_null):
            num = pd.to_numeric(non_null, errors="coerce").dropna()
            if len(num):
                constraints["minimum"] = num.min()
                constraints["maximum"] = num.max()
        if dtype in {"string", "categorical"} and len(non_null):
            lengths = non_null.astype(str).str.len()
            if pattern is None:
                constraints["min_length"] = int(lengths.min())
                constraints["max_length"] = int(lengths.max())
        if pattern:
            constraints["pattern"] = pattern
        if dtype == "categorical" and len(non_null):
            top = non_null.value_counts()
            allowed = top[top >= max(1, int(len(non_null) * 0.01))].index.tolist()
            if 0 < len(allowed) <= 50:
                constraints["allowed_values"] = allowed

        if constraints:
            col["constraints"] = constraints
        columns.append(col)

        null_thresholds[str(column)] = (
            0.0 if required else round(min(1.0, null_rate + 0.01), 4)
        )
        if unique and not primary_key:
            primary_key = [str(column)]

    return {
        "version": "1.0",
        "name": name,
        "source": {"filename": name, "rows": int(len(df)), "columns": int(len(df.columns))},
        "primary_key": primary_key,
        "columns": columns,
        "null_thresholds": null_thresholds,
        "referential_constraints": [],
        "business_rules": [],
    }
