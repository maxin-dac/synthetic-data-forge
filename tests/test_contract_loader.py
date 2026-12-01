import pandas as pd
import pytest

from core.contract_loader import (
    infer_contract_from_df,
    load_contract_text,
    validate_contract_structure,
)


def test_load_json_contract():
    text = '{"columns": [{"name": "id", "type": "integer", "required": true}]}'
    contract = load_contract_text(text)
    assert contract["columns"][0]["name"] == "id"


def test_load_yaml_contract():
    text = "columns:\n  - name: id\n    type: integer\n    required: true\n"
    contract = load_contract_text(text)
    assert contract["columns"][0]["type"] == "integer"


def test_load_invalid_raises():
    with pytest.raises(ValueError):
        load_contract_text("")


def test_structure_errors_unknown_type():
    contract = {"columns": [{"name": "a", "type": "weird"}]}
    errors = validate_contract_structure(contract)
    assert any("unknown type" in e for e in errors)


def test_structure_errors_unknown_pattern():
    contract = {
        "columns": [
            {"name": "a", "type": "string", "constraints": {"pattern": "email_address"}}
        ]
    }
    errors = validate_contract_structure(contract)
    assert any("unknown pattern" in e for e in errors)


def test_structure_ok():
    contract = {
        "columns": [
            {"name": "id", "type": "integer", "required": True, "unique": True,
             "constraints": {"minimum": 0, "maximum": 100}},
            {"name": "mail", "type": "string",
             "constraints": {"pattern": "email"}},
        ]
    }
    assert validate_contract_structure(contract) == []


def test_infer_contract_types():
    df = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "note": [1.5, 2.5, 3.5, 4.5],
            "cat": ["a", "b", "a", "b"],
            "quand": ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"],
            "mail": ["a@b.fr", "c@d.fr", "e@f.fr", "g@h.fr"],
        }
    )
    contract = infer_contract_from_df(df)
    types = {c["name"]: c["type"] for c in contract["columns"]}
    assert types["id"] == "integer"
    assert types["note"] == "float"
    assert types["cat"] == "categorical"
    assert types["quand"] == "date"
    assert types["mail"] == "string"

    mail = next(c for c in contract["columns"] if c["name"] == "mail")
    assert mail["constraints"]["pattern"] == "email"

    cat = next(c for c in contract["columns"] if c["name"] == "cat")
    assert cat["constraints"]["allowed_values"] == ["a", "b"]

    # id is fully unique -> primary key candidate
    assert contract["primary_key"] == ["id"]


def test_infer_null_thresholds():
    df = pd.DataFrame({"a": [1, None, 3, 4], "b": [1, 2, 3, None]})
    contract = infer_contract_from_df(df)
    # threshold = observed null rate + 1 point (same rule as data-contract-studio)
    assert contract["null_thresholds"]["a"] == pytest.approx(0.26)
    assert contract["null_thresholds"]["b"] == pytest.approx(0.26)
    a = next(c for c in contract["columns"] if c["name"] == "a")
    assert a["required"] is False  # 25% nulls -> not required
