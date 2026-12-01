import pandas as pd

from core.validation import validate_against_contract


def _contract(**overrides):
    col = {
        "name": "n",
        "type": "integer",
        "required": True,
        "constraints": {"minimum": 0, "maximum": 100},
    }
    col.update(overrides)
    return {"columns": [col], "null_thresholds": {}}


def _report(df, contract):
    return validate_against_contract(df, contract)


def test_pass_on_valid_data():
    df = pd.DataFrame({"n": [1, 2, 3, 4, 5]})
    report = _report(df, _contract())
    assert report["failed"] == 0
    assert report["score"] == 1.0


def test_fail_on_out_of_bounds():
    df = pd.DataFrame({"n": [1, 200, -5, 4, 5]})
    report = _report(df, _contract())
    failed = [r for r in report["results"] if r["status"] == "fail"]
    assert any(r["rule"] == "range" for r in failed)


def test_fail_on_required_nulls():
    df = pd.DataFrame({"n": [1, None, 3, 4, 5]})
    report = _report(df, _contract())
    assert any(
        r["rule"] == "required" and r["status"] == "fail"
        for r in report["results"]
    )


def test_fail_on_type_mismatch():
    df = pd.DataFrame({"n": [1, 2, "abc", 4, 5]})
    report = _report(df, _contract())
    assert any(
        r["rule"] == "type" and r["status"] == "fail"
        for r in report["results"]
    )


def test_date_bounds_compared_as_timestamps():
    contract = {
        "columns": [
            {
                "name": "quand",
                "type": "date",
                "required": True,
                "constraints": {
                    "minimum": "2024-01-01T00:00:00",
                    "maximum": "2024-12-31",
                },
            }
        ],
        "null_thresholds": {},
    }
    ok = pd.DataFrame({"quand": ["2024-06-15", "2024-03-01"]})
    report = validate_against_contract(ok, contract)
    # no crash comparing ISO strings (the float() bug of validator v1)
    range_fails = [
        r for r in report["results"]
        if r["rule"] == "range" and r["status"] == "fail"
    ]
    assert range_fails == []

    bad = pd.DataFrame({"quand": ["2025-06-15", "2024-03-01"]})
    report = validate_against_contract(bad, contract)
    assert any(
        r["rule"] == "range" and r["status"] == "fail"
        for r in report["results"]
    )


def test_unknown_pattern_warns_not_fails():
    contract = {
        "columns": [
            {"name": "s", "type": "string",
             "constraints": {"pattern": "email_address"}}
        ],
        "null_thresholds": {},
    }
    df = pd.DataFrame({"s": ["a", "b"]})
    report = validate_against_contract(df, contract)
    assert any(
        r["rule"] == "pattern" and r["status"] == "warning"
        for r in report["results"]
    )


def test_empty_reference_warns():
    contract = {
        "columns": [{"name": "c", "type": "string"}],
        "null_thresholds": {},
        "referential_constraints": [{"column": "c", "reference": []}],
    }
    df = pd.DataFrame({"c": ["x", "y"]})
    report = validate_against_contract(df, contract)
    assert any(
        r["rule"] == "referential" and r["status"] == "warning"
        for r in report["results"]
    )


def test_unique_violation():
    contract = _contract(unique=True)
    df = pd.DataFrame({"n": [1, 1, 3, 4, 5]})
    report = _report(df, contract)
    assert any(
        r["rule"] == "unique" and r["status"] == "fail"
        for r in report["results"]
    )
