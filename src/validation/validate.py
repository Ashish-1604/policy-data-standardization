"""Metadata-driven validation for standardized policy records."""

import json
import math
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd


def load_rules(path="config/rules.json"):
    """Load validation rules from a JSON configuration file."""
    with open(path, "r", encoding="utf-8-sig") as rules_file:
        config = json.load(rules_file)
    if not isinstance(config, dict) or not isinstance(config.get("rules"), list):
        raise ValueError("Rules file must contain a 'rules' list")
    return config


def _is_missing(value):
    """Treat None, NaN, and blank strings as missing input."""
    if value is None:
        return True
    try:
        if value != value:  # NaN is the only common value unequal to itself.
            return True
    except (TypeError, ValueError):
        pass
    return str(value).strip() == ""


def _finite_decimal(value):
    """Convert a value to a finite Decimal, or return None when invalid."""
    try:
        number = Decimal(str(value).strip())
        if not number.is_finite() or not math.isfinite(float(number)):
            return None
        return number
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        return None


def check_row(row, seen_ids, rules):
    """Return every configured validation error for one row."""
    errors = []
    rule_list = rules["rules"] if isinstance(rules, dict) else rules

    for rule in rule_list:
        rule_type = rule["type"]
        if rule_type == "required":
            field = rule["field"]
            if _is_missing(row.get(field)):
                errors.append(rule["error_message"].format(field=field))
        elif rule_type == "required_fields":
            for field in rule["fields"]:
                if _is_missing(row.get(field)):
                    errors.append(rule["error_message"].format(field=field))
        elif rule_type == "numeric":
            value = row.get(rule["field"])
            if not _is_missing(value) and _finite_decimal(value) is None:
                errors.append(rule["error_message"])
        elif rule_type == "greater_than":
            value = row.get(rule["field"])
            if not _is_missing(value):
                number = _finite_decimal(value)
                if number is not None and number <= Decimal(str(rule["value"])):
                    errors.append(rule["error_message"])
        elif rule_type == "date_format":
            value = row.get(rule["field"])
            if not _is_missing(value):
                date_text = str(value).strip()
                try:
                    parsed_date = datetime.strptime(date_text, rule["format"])
                    if parsed_date.strftime(rule["format"]) != date_text:
                        raise ValueError("Date does not match the configured format")
                except ValueError:
                    errors.append(rule["error_message"])
        elif rule_type == "allowed_values":
            value = row.get(rule["field"])
            if not _is_missing(value) and str(value).strip() not in rule["allowed_values"]:
                errors.append(rule["error_message"])
        elif rule_type == "unique":
            value = row.get(rule["field"])
            if not _is_missing(value):
                identifier = str(value).strip()
                if identifier in seen_ids:
                    errors.append(rule["error_message"])
                else:
                    seen_ids.add(identifier)

    return errors


def validate(df, rules_path="config/rules.json"):
    """Split standardized rows into valid and invalid DataFrames."""
    rules = load_rules(rules_path)
    columns = list(df.columns)
    normalized = df.copy()
    for column in columns:
        normalized[column] = normalized[column].map(
            lambda value: "" if _is_missing(value) else str(value)
        )

    seen_ids = set()
    valid_rows = []
    invalid_rows = []

    for _, source_row in normalized.iterrows():
        row = source_row.to_dict()
        errors = check_row(row, seen_ids, rules)
        if errors:
            row["error_reason"] = "; ".join(errors)
            invalid_rows.append(row)
        else:
            row["premium"] = float(_finite_decimal(row["premium"]))
            valid_rows.append(row)

    valid_df = pd.DataFrame(valid_rows, columns=columns)
    invalid_df = pd.DataFrame(invalid_rows, columns=columns + ["error_reason"])
    if "premium" in valid_df.columns:
        valid_df["premium"] = pd.to_numeric(valid_df["premium"], errors="coerce").astype(float)

    assert len(df) == len(valid_df) + len(invalid_df), "Validation lost one or more input rows"
    return valid_df, invalid_df


def _demo_dataframe():
    """Create the agreed hand-made sample until the mapping code is ready."""
    columns = [
        "policy_id", "customer_id", "customer_name", "policy_type", "premium",
        "start_date", "city", "region", "source_file", "extra_info",
    ]
    rows = [
        ["P1001", "C101", "John Smith", "Property", "1500", "2026-01-01", "", "England", "england.csv", ""],
        ["P2002", "", "Sarah Taylor", "Motor", "ABC", "2026-02-10", "Glasgow", "Scotland", "scotland.csv", ""],
        ["P3002", "", "Emma Davies", "Motor", "-500", "2026-04-01", "", "Wales", "wales.csv", ""],
        ["", "C1", "Some Name", "Motor", "1000", "2026-01-01", "", "England", "england.csv", ""],
        ["P1023", "C1", "A B", "Pets", "1000", "2026-01-01", "", "England", "england.csv", ""],
        ["P1026", "C1", "A B", "Motor", "1000", "2026-13-45", "", "Wales", "wales.csv", ""],
        ["P1006", "C1", "A B", "Motor", "1000", "2026-01-01", "", "Scotland", "scotland.csv", ""],
        ["P1006", "C1", "A B", "Motor", "1000", "2026-01-01", "", "Scotland", "scotland.csv", ""],
    ]
    return pd.DataFrame(rows, columns=columns, dtype=str)


if __name__ == "__main__":
    valid, invalid = validate(_demo_dataframe())
    print("VALID RECORDS")
    print(valid.to_string(index=False))
    print("\nINVALID RECORDS")
    print(invalid.to_string(index=False))
    print(f"\nTotal: {len(valid) + len(invalid)} | Valid: {len(valid)} | Invalid: {len(invalid)}")
