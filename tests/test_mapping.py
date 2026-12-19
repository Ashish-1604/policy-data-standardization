import json
from pathlib import Path

import pandas as pd

from src.mapping.standardize import (
    STANDARD_COLUMNS,
    clean_premium,
    parse_date,
    standardize_file,
)
from src.mapping.ai_suggest import suggest_mapping


MAPPING_PATH = Path(__file__).resolve().parents[1] / "config" / "mapping.json"


def _write_csv(tmp_path, columns, rows, filename="Scotland_Policies.csv"):
    csv_path = tmp_path / filename
    pd.DataFrame(rows, columns=columns).to_csv(csv_path, index=False)
    return csv_path


def test_scotland_maps_six_fields(tmp_path):
    columns = [
        "Customer_Name",
        "Policy_Number",
        "Premium_Amount",
        "Insurance_Type",
        "Effective_Date",
        "City",
        "Postcode",
        "Expiry_Date",
        "Agent_Code",
        "Payment_Frequency",
        "Risk_Score",
        "Sales_Channel",
    ]
    rows = [[
        "Maya Singh",
        "SC-100",
        "1,800",
        "motor ",
        "15/01/2026",
        "Edinburgh",
        "EH1",
        "15/01/2027",
        "AG-3",
        "Monthly",
        "4",
        "Online",
    ]]

    result = standardize_file(_write_csv(tmp_path, columns, rows), MAPPING_PATH)

    assert result.loc[0, "policy_id"] == "SC-100"
    assert result.loc[0, "customer_name"] == "Maya Singh"
    assert result.loc[0, "premium"] == "1800"
    assert result.loc[0, "policy_type"] == "Motor"
    assert result.loc[0, "start_date"] == "2026-01-15"
    assert result.loc[0, "city"] == "Edinburgh"


def test_shuffled_columns_still_map_by_name(tmp_path):
    columns = [
        "City",
        "Effective_Date",
        "Insurance_Type",
        "Premium_Amount",
        "Policy_Number",
        "Customer_Name",
    ]
    rows = [["Cardiff", "15/01/2026", "home", "900", "W-8", "Ravi Shah"]]

    result = standardize_file(_write_csv(tmp_path, columns, rows), MAPPING_PATH)

    assert result.loc[0, "policy_id"] == "W-8"
    assert result.loc[0, "customer_name"] == "Ravi Shah"
    assert result.loc[0, "policy_type"] == "Home"
    assert result.loc[0, "city"] == "Cardiff"
    assert list(result.columns) == STANDARD_COLUMNS


def test_parse_date_supported_and_invalid_values():
    assert parse_date("15/01/2026") == "2026-01-15"
    assert parse_date("15-Jan-2026") == "2026-01-15"
    assert parse_date("bad date") == "bad date"


def test_clean_premium_values():
    assert clean_premium("Â£4,400") == "4400"
    assert clean_premium(" 2,500 ") == "2500"
    assert clean_premium("ABC") == "ABC"


def test_rows_are_preserved_and_unknown_columns_go_to_extra_info(tmp_path):
    columns = ["Policy_Number", "Branch", "Customer_Name"]
    rows = [["NI-1", "Belfast", "Alex"], ["NI-2", "Derry", "Sam"]]

    result = standardize_file(
        _write_csv(tmp_path, columns, rows, "NorthernIreland_Policies.csv"),
        MAPPING_PATH,
    )

    assert len(result) == len(rows)
    assert result.loc[0, "region"] == "Northern Ireland"
    assert result.loc[1, "customer_id"] == ""
    assert json.loads(result.loc[0, "extra_info"]) == {"Branch": "Belfast"}
    assert json.loads(result.loc[1, "extra_info"]) == {"Branch": "Derry"}


def test_ai_suggestion_uses_difflib_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    suggestions = suggest_mapping(["policy_id", "unknown"], ["policy_id"])

    assert suggestions == {"policy_id": "policy_id", "unknown": None}
