"""Metadata-driven validation for standardized policy records."""

import json
import math
from datetime import datetime
from decimal import Decimal, InvalidOperation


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
