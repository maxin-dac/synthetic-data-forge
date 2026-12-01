"""Synthetic Data Forge - UI components (suite base + contract/validate renders)."""
from __future__ import annotations

import html
from typing import Any, Iterable

import pandas as pd
import streamlit as st

from i18n.catalog import t


_WARN_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 3l9 16H3z"/><path d="M12 10v4"/><path d="M12 17l.01 0"/></svg>'
)

_OK_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M5 12l4 4 10-10"/></svg>'
)


def esc(value: Any) -> str:
    return html.escape(str(value))


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(
        f'<div class="pg-h"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def section(title: str) -> None:
    st.markdown(f'<div class="sec-h">{esc(title)}</div>', unsafe_allow_html=True)


def card(inner_html: str) -> None:
    st.markdown(f'<div class="card">{inner_html}</div>', unsafe_allow_html=True)


def kv_grid(items: Iterable[tuple[str, Any]]) -> None:
    cells = "".join(
        f'<div class="kvcell"><div class="k">{esc(k)}</div><div class="v">{esc(v)}</div></div>'
        for k, v in items
    )
    st.markdown(f'<div class="kvgrid">{cells}</div>', unsafe_allow_html=True)


def warn_box(message: str) -> None:
    st.markdown(
        f'<div class="warnbox">{_WARN_SVG}<span>{esc(message)}</span></div>',
        unsafe_allow_html=True,
    )


def ok_box(message: str) -> None:
    st.markdown(
        f'<div class="okbox">{_OK_SVG}<span>{esc(message)}</span></div>',
        unsafe_allow_html=True,
    )


def info_box(message: str) -> None:
    st.markdown(
        f'<div class="infobox"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg><span>{esc(message)}</span></div>',
        unsafe_allow_html=True,
    )


def err_box(message: str) -> None:
    st.markdown(
        f'<div class="errbox"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/></svg><span>{esc(message)}</span></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------- app-specific

def render_contract_table(contract, lang: str) -> None:
    rows = []
    for col in contract.get("columns", []):
        constraints = col.get("constraints", {}) or {}
        bits = []
        if "minimum" in constraints or "maximum" in constraints:
            bits.append(f"[{constraints.get('minimum', '-∞')} .. {constraints.get('maximum', '∞')}]")
        if "pattern" in constraints:
            bits.append(f"@{constraints['pattern']}")
        if "allowed_values" in constraints:
            n = len(constraints["allowed_values"])
            bits.append(f"{{{n} valeurs}}")
        if "min_length" in constraints or "max_length" in constraints:
            bits.append(f"len {constraints.get('min_length', 0)}-{constraints.get('max_length', '∞')}")
        rows.append(
            {
                "column": col.get("name"),
                "type": col.get("type"),
                "required": t("yes", lang) if col.get("required") else "-",
                "unique": t("yes", lang) if col.get("unique") or col.get("primary_key") else "-",
                "constraints": " ".join(bits) or "-",
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_validation_report(report: dict | None, lang: str) -> None:
    if not report:
        info_box(t("val_none", lang))
        return

    kv_grid(
        [
            (t("val_score", lang), f"{report.get('score', 0):.2%}"),
            (t("val_passed", lang), report.get("passed", 0)),
            (t("val_failed", lang), report.get("failed", 0)),
            (t("val_warnings", lang), report.get("warnings", 0)),
        ]
    )

    rows = [
        {
            "column": r.get("column"),
            "rule": r.get("rule"),
            "status": r.get("status"),
            "message": r.get("message") or "-",
        }
        for r in report.get("results", [])
    ]
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
