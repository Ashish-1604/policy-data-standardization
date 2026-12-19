from pathlib import Path

import pandas as pd
import pytest

from src.validation.validate import load_rules, summary, validate, write_outputs


ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "config" / "rules.json"
COLUMNS = [
    "policy_id", "customer_id", "customer_name", "policy_type", "premium",
    "start_date", "city", "region", "source_file", "extra_info",
]


def policy(**changes):
    row = {
        "policy_id": "P1001",
        "customer_id": "C101",
        "customer_name": "John Smith",
        "policy_type": "Property",
        "premium": "1500",
        "start_date": "2026-01-01",
        "city": "",
        "region": "England",
        "source_file": "england.csv",
        "extra_info": "",
    }
    row.update(changes)
    return row


def run_one(row):
    valid, invalid = validate(pd.DataFrame([row], columns=COLUMNS), RULES_PATH)
    return valid, invalid


def test_rules_file_has_seven_configured_rules():
    rules = load_rules(RULES_PATH)
    assert [rule["id"] for rule in rules["rules"]] == list(range(1, 8))


def test_required_fields_are_rejected():
    for field in ("policy_id", "customer_name", "policy_type", "premium", "start_date"):
        _, invalid = run_one(policy(**{field: ""}))
        assert not invalid.empty, f"{field} should be required"
        assert "Missing" in invalid.iloc[0]["error_reason"]


def test_nonnumeric_premium_is_rejected():
    _, invalid = run_one(policy(premium="ABC"))
    assert invalid.iloc[0]["error_reason"] == "Premium is not numeric"


@pytest.mark.parametrize("premium", ["-500", "0"])
def test_premium_must_be_greater_than_zero(premium):
    _, invalid = run_one(policy(premium=premium))
    assert invalid.iloc[0]["error_reason"] == "Premium must be greater than 0"


@pytest.mark.parametrize("date_text", ["2026-13-45", "31-Feb-2026", "2026-2-01"])
def test_start_date_must_be_a_real_iso_date(date_text):
    _, invalid = run_one(policy(start_date=date_text))
    assert invalid.iloc[0]["error_reason"] == "Invalid start date"


def test_unknown_policy_type_is_rejected():
    _, invalid = run_one(policy(policy_type="Pets"))
    assert invalid.iloc[0]["error_reason"] == "Unknown policy type"


def test_first_policy_id_is_kept_and_later_duplicate_is_rejected():
    rows = [policy(policy_id="P1006"), policy(policy_id="P1006")]
    valid, invalid = validate(pd.DataFrame(rows, columns=COLUMNS), RULES_PATH)
    assert len(valid) == 1
    assert len(invalid) == 1
    assert invalid.iloc[0]["error_reason"] == "Duplicate policy_id"


def test_one_row_collects_all_errors():
    _, invalid = run_one(policy(policy_type="Pets", premium="-500"))
    reasons = invalid.iloc[0]["error_reason"]
    assert "Unknown policy type" in reasons
    assert "Premium must be greater than 0" in reasons
    assert reasons.count(";") == 1


def test_no_rows_are_lost_and_valid_premium_is_float():
    rows = [policy(), policy(premium="ABC"), policy(policy_id="P1002", premium="1200")]
    valid, invalid = validate(pd.DataFrame(rows, columns=COLUMNS), RULES_PATH)
    assert len(rows) == len(valid) + len(invalid)
    assert len(valid) == 2
    assert len(invalid) == 1
    assert valid["premium"].map(lambda value: isinstance(value, float)).all()
    assert list(valid.columns) == COLUMNS
    assert list(invalid.columns) == COLUMNS + ["error_reason"]


def test_summary_counts_records_and_top_error_per_region():
    rows = [
        policy(region="England"),
        policy(policy_id="P1002", region="England", premium="ABC"),
        policy(policy_id="P2001", region="Scotland", policy_type="Pets"),
    ]
    valid, invalid = validate(pd.DataFrame(rows, columns=COLUMNS), RULES_PATH)
    report = summary(valid, invalid).set_index("region")
    assert report.loc["England", ["total", "valid", "invalid"]].tolist() == [2, 1, 1]
    assert report.loc["England", "top_error"] == "Premium is not numeric"
    assert report.loc["Scotland", "top_error"] == "Unknown policy type"


def test_outputs_are_written_by_region(tmp_path):
    rows = [policy(), policy(policy_id="P1002", premium="ABC", region="Scotland")]
    valid, invalid = validate(pd.DataFrame(rows, columns=COLUMNS), RULES_PATH)
    write_outputs(valid, invalid, tmp_path)
    assert (tmp_path / "valid" / "England.csv").exists()
    assert (tmp_path / "invalid" / "Scotland.csv").exists()
    assert (tmp_path / "summary.csv").exists()
