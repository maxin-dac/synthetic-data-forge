import pandas as pd
import pytest

from core.generator import generate_dataframe
from core.contract_loader import infer_contract_from_df, load_contract_text
from core.validation import validate_against_contract


CONTRACT = """
columns:
  - name: id
    type: integer
    required: true
    unique: true
    constraints:
      minimum: 1
      maximum: 100000
  - name: score
    type: float
    constraints:
      minimum: 0.0
      maximum: 10.0
  - name: actif
    type: boolean
  - name: statut
    type: categorical
    constraints:
      allowed_values: [actif, inactif, suspendu]
  - name: mail
    type: string
    constraints:
      pattern: email
  - name: date_naissance
    type: date
    constraints:
      minimum: "1980-01-01"
      maximum: "2005-12-31"
null_thresholds:
  score: 0.1
  statut: 0.05
"""


def _contract():
    return load_contract_text(CONTRACT)


def test_generate_respects_types_and_bounds():
    df, _ = generate_dataframe(_contract(), n_rows=100, seed=42)
    assert len(df) == 100
    assert df["id"].notna().all()
    assert df["id"].is_unique
    assert df["score"].dropna().between(0.0, 10.0).all()
    assert set(df["statut"].dropna()).issubset({"actif", "inactif", "suspendu"})
    assert df["mail"].dropna().str.contains("@").all()


def test_seed_reproducibility():
    df1, _ = generate_dataframe(_contract(), n_rows=50, seed=7)
    df2, _ = generate_dataframe(_contract(), n_rows=50, seed=7)
    pd.testing.assert_frame_equal(df1, df2)
    df3, _ = generate_dataframe(_contract(), n_rows=50, seed=8)
    assert not df1["mail"].equals(df3["mail"])


def test_dates_within_bounds_iso():
    df, _ = generate_dataframe(_contract(), n_rows=40, seed=1)
    dates = pd.to_datetime(df["date_naissance"], errors="coerce")
    assert dates.notna().all()
    assert (dates >= pd.Timestamp("1980-01-01")).all()
    assert (dates <= pd.Timestamp("2005-12-31")).all()


def test_null_thresholds_respected():
    df, _ = generate_dataframe(_contract(), n_rows=200, seed=3)
    # score allows up to 10% nulls (binomial around 10%)
    assert df["score"].isna().mean() <= 0.20
    # id is required: never null
    assert df["id"].notna().all()


def test_business_rule_conditional_required():
    contract = {
        "columns": [
            {"name": "type", "type": "categorical",
             "constraints": {"allowed_values": ["a", "b"]}},
            {"name": "valeur", "type": "string"},
        ],
        "null_thresholds": {"valeur": 1.0},
        "business_rules": [
            {"type": "conditional_required",
             "trigger_column": "type", "trigger_value": "a",
             "required_column": "valeur"},
        ],
    }
    df, _ = generate_dataframe(contract, n_rows=60, seed=5)
    a_rows = df[df["type"] == "a"]
    assert a_rows["valeur"].notna().all()


def test_referential_constraint_samples_reference():
    contract = {
        "columns": [{"name": "pays", "type": "string"}],
        "referential_constraints": [
            {"column": "pays", "reference": ["FR", "BE", "CH"]}
        ],
    }
    df, _ = generate_dataframe(contract, n_rows=30, seed=9)
    assert set(df["pays"]).issubset({"FR", "BE", "CH"})


def test_round_trip_infer_generate_validate():
    """sample CSV -> inferred contract -> synthetic data -> validates 100%."""
    sample = pd.DataFrame(
        {
            # 30 distinct ids with room for the 20 generated rows
            "ident": list(range(100, 130)),
            "groupe": ["a", "b"] * 15,
            "montant": [round(10.0 + i * 0.75, 2) for i in range(30)],
        }
    )
    contract = infer_contract_from_df(sample, name="sample")
    contract["null_thresholds"] = {}
    df, _ = generate_dataframe(contract, n_rows=20, seed=11)
    report = validate_against_contract(df, contract)
    assert report["failed"] == 0
    assert report["score"] == 1.0


def test_unknown_pattern_falls_back_with_warning():
    contract = {
        "columns": [
            {"name": "x", "type": "string",
             "constraints": {"pattern": "custom_regex"}}
        ]
    }
    df, warnings = generate_dataframe(contract, n_rows=10, seed=1)
    assert len(df) == 10
    assert any("cannot be generated" in w for w in warnings)
