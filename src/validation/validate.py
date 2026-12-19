"""Metadata-driven validation for standardized policy records."""

import json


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

    return errors
