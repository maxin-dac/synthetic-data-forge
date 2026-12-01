from __future__ import annotations

import json
import pathlib
from urllib.parse import quote

import pandas as pd
import streamlit as st

from core.contract_loader import (
    infer_contract_from_df,
    load_contract_text,
    validate_contract_structure,
)
from core.io import read_csv_bytes
from core.generator import generate_dataframe
from core.validation import validate_against_contract
from i18n.catalog import t
from ui.components import (
    card,
    esc,
    info_box,
    kv_grid,
    ok_box,
    page_header,
    render_contract_table,
    render_validation_report,
    section,
    warn_box,
)
from ui.nav import render_topbar
from ui.theme import load_css


ROOT = pathlib.Path(__file__).resolve().parent

_FAV_BODY = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'>"
    "<rect width='24' height='24' rx='6' fill='#4f46e5'/>"
    "<g fill='none' stroke='#ffffff' stroke-width='1.8' "
    "stroke-linecap='round' stroke-linejoin='round'>"
    "<path d='M9 4.5h6'/>"
    "<path d='M10 4.5v5L6 16.7a2.2 2.2 0 0 0 2 3.2h8a2.2 2.2 0 0 0 2-3.2L14 9.5v-5'/>"
    "<path d='M7.7 13.5h8.6'/>"
    "</g></svg>"
)
FAVICON = "data:image/svg+xml," + quote(_FAV_BODY, safe="")


def _read_version() -> str:
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


VERSION = _read_version()


def _dump_yaml(contract: dict) -> str:
    try:
        import yaml
        return yaml.safe_dump(contract, sort_keys=False, allow_unicode=True)
    except ImportError:
        return json.dumps(contract, indent=2, ensure_ascii=False)


def init_state() -> None:
    s = st.session_state
    s.setdefault("lang", "en")
    s.setdefault("nav_view", "home")
    s.setdefault("contract", None)
    s.setdefault("contract_text", None)
    s.setdefault("contract_errors", [])
    s.setdefault("gen_rows", 200)
    s.setdefault("gen_seed", 42)
    s.setdefault("generated", None)
    s.setdefault("gen_warnings", [])
    s.setdefault("validation", None)


def require_contract() -> bool:
    if st.session_state.contract is None:
        warn_box(t("err_nocontract", st.session_state.lang))
        return False
    return True


def require_generated() -> bool:
    if st.session_state.generated is None:
        warn_box(t("err_nogen", st.session_state.lang))
        return False
    return True


def page_home() -> None:
    lang = st.session_state.lang
    s = st.session_state

    page_header(t("home_title", lang), t("home_sub", lang))

    section(t("home_how", lang))
    steps = "".join(
        f"<li>{esc(t(k, lang)).replace('**', '<b>')}</li>"
        for k in ("home_s1", "home_s2", "home_s3")
    )
    card(f"<ol>{steps}</ol>")

    section(t("home_status", lang))
    kv_grid(
        [
            (t("st_cols", lang), len(s.contract["columns"]) if s.contract else "-"),
            (t("st_rows", lang), len(s.generated) if s.generated is not None else "-"),
            (t("st_generated", lang), t("yes", lang) if s.generated is not None else t("st_missing", lang)),
            (t("st_score", lang),
             f"{s.validation.get('score', 0):.2%}" if s.validation else "-"),
        ]
    )

    if s.contract is None:
        warn_box(t("st_notloaded", lang))
    else:
        ok_box(t("st_ready", lang))


def page_contract() -> None:
    lang = st.session_state.lang
    s = st.session_state

    page_header(t("ctr_title", lang), t("ctr_sub", lang))

    section(t("ctr_source", lang))
    c1, c2 = st.tabs([t("ctr_paste", lang), t("ctr_infer", lang)])

    with c1:
        text = st.text_area(
            t("ctr_paste", lang), value=s.contract_text or "", height=300,
            key="contract_paste", label_visibility="collapsed",
        )
        if st.button(t("ctr_load", lang), type="primary", use_container_width=True):
            try:
                contract = load_contract_text(text)
                errors = validate_contract_structure(contract)
                s.contract = contract
                s.contract_text = _dump_yaml(contract)
                s.contract_errors = errors
                s.generated = None
                s.validation = None
                st.rerun()
            except Exception as exc:
                warn_box(t("ctr_invalid", lang, err=str(exc)))

    with c2:
        up = st.file_uploader(t("ctr_infer", lang), type=["csv"], key="sample_csv")
        if up is not None and st.button(
            t("ctr_inferbtn", lang), type="primary", use_container_width=True
        ):
            try:
                df, _, _, _ = read_csv_bytes(up.getvalue(), max_rows=50_000)
                contract = infer_contract_from_df(df, name=up.name)
                errors = validate_contract_structure(contract)
                s.contract = contract
                s.contract_text = _dump_yaml(contract)
                s.contract_errors = errors
                s.generated = None
                s.validation = None
                st.rerun()
            except Exception as exc:
                warn_box(t("ctr_invalid", lang, err=str(exc)))

    if s.contract is not None:
        if s.contract_errors:
            section(t("ctr_errors", lang))
            card(
                "<ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in s.contract_errors)
                + "</ul>"
            )

        section(t("ctr_summary", lang))
        render_contract_table(s.contract, lang)

        section(t("ctr_editor", lang))
        edited = st.text_area(
            t("ctr_editor", lang), value=s.contract_text or "", height=420,
            key="contract_editor", label_visibility="collapsed",
        )
        if st.button(t("ctr_save", lang), type="primary", use_container_width=True):
            try:
                contract = load_contract_text(edited)
                s.contract = contract
                s.contract_text = _dump_yaml(contract)
                s.contract_errors = validate_contract_structure(contract)
                s.generated = None
                s.validation = None
                ok_box(t("ctr_saved", lang))
                st.rerun()
            except Exception as exc:
                warn_box(t("ctr_invalid", lang, err=str(exc)))


def page_configure() -> None:
    lang = st.session_state.lang
    s = st.session_state

    page_header(t("cfg_title", lang), t("cfg_sub", lang))

    if not require_contract():
        return

    c1, c2 = st.columns(2)
    with c1:
        st.number_input(
            t("cfg_rows", lang), min_value=1, max_value=1_000_000,
            value=int(s.gen_rows), step=50, key="gen_rows",
            help=t("cfg_rows_help", lang),
        )
    with c2:
        st.number_input(
            t("cfg_seed", lang), min_value=0, max_value=2_000_000_000,
            value=int(s.gen_seed), step=1, key="gen_seed",
            help=t("cfg_seed_help", lang),
        )

    section(t("ctr_summary", lang))
    render_contract_table(s.contract, lang)


def page_generate() -> None:
    lang = st.session_state.lang
    s = st.session_state

    page_header(t("gen_title", lang), t("gen_sub", lang))

    if not require_contract():
        return

    if st.button(t("gen_run", lang), type="primary", use_container_width=True):
        try:
            df, warnings = generate_dataframe(
                s.contract, n_rows=int(s.gen_rows), seed=int(s.gen_seed)
            )
            s.generated = df
            s.gen_warnings = warnings
            s.validation = None
        except Exception as exc:
            warn_box(t("ctr_invalid", lang, err=str(exc)))
        st.rerun()

    if s.generated is None:
        return

    ok_box(t("gen_done", lang, rows=len(s.generated), cols=len(s.generated.columns)))

    section(t("gen_warnings", lang))
    if s.gen_warnings:
        card("<ul>" + "".join(f"<li>{esc(w)}</li>" for w in s.gen_warnings) + "</ul>")
    else:
        ok_box(t("gen_nowarn", lang))

    section(t("gen_preview", lang))
    st.dataframe(s.generated.head(50), use_container_width=True, hide_index=True)


def page_validate() -> None:
    lang = st.session_state.lang
    s = st.session_state

    page_header(t("val_title", lang), t("val_sub", lang))

    if not (require_contract() and require_generated()):
        return

    if st.button(t("val_run", lang), type="primary", use_container_width=True):
        s.validation = validate_against_contract(s.generated, s.contract)
        st.rerun()

    section(t("val_title", lang))
    render_validation_report(s.validation, lang)


def page_export() -> None:
    lang = st.session_state.lang
    s = st.session_state

    page_header(t("exp_title", lang), t("exp_sub", lang))

    if not require_generated():
        return

    csv_bytes = s.generated.to_csv(index=False).encode("utf-8")
    dataset_json = s.generated.to_json(orient="records", indent=2).encode("utf-8")
    contract_yaml = (s.contract_text or _dump_yaml(s.contract or {})).encode("utf-8")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            t("exp_csv", lang), data=csv_bytes,
            file_name="synthetic_dataset.csv", mime="text/csv", use_container_width=True,
        )
    with c2:
        st.download_button(
            t("exp_json", lang), data=dataset_json,
            file_name="synthetic_dataset.json", mime="application/json", use_container_width=True,
        )
    with c3:
        st.download_button(
            t("exp_contract", lang), data=contract_yaml,
            file_name="contract.yaml", mime="text/yaml", use_container_width=True,
        )


ROUTES = {
    "home": page_home,
    "contract": page_contract,
    "configure": page_configure,
    "generate": page_generate,
    "validate": page_validate,
    "export": page_export,
}


def main() -> None:
    st.set_page_config(
        page_title="Synthetic Data Forge",
        page_icon=FAVICON,
        layout="wide",
        initial_sidebar_state="expanded",
    )

    init_state()
    load_css()
    view = render_topbar(VERSION)
    ROUTES[view]()


if __name__ == "__main__":
    main()
