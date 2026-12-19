import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd


STANDARD_COLUMNS = [
    "policy_id",
    "customer_id",
    "customer_name",
    "policy_type",
    "premium",
    "start_date",
    "city",
    "region",
    "source_file",
    "extra_info",
]


def normalize(name):
    """Lowercase a column name and remove spaces, underscores, and hyphens."""
    return re.sub(r"[\s_-]+", "", str(name)).lower()


def load_mapping(path):
    """Return a lookup from normalized source names to standard fields."""
    with Path(path).open("r", encoding="utf-8") as mapping_file:
        mapping = json.load(mapping_file)

    lookup = {}

    for standard_field, source_names in mapping.items():
        if not isinstance(source_names, list):
            raise ValueError(f"Mapping for {standard_field!r} must be a list.")

        for source_name in source_names:
            normalized_name = normalize(source_name)

            if normalized_name in lookup:
                raise ValueError(
                    f"Source name {source_name!r} is mapped more than once."
                )

            lookup[normalized_name] = standard_field

    return lookup


def detect_region(filename):
    """Get a readable region name from a policy filename."""
    region = Path(filename).stem

    if region.lower().endswith("_policies"):
        region = region[:-len("_policies")]

    region = region.replace("_", " ")

    if region.lower() == "northernireland":
        return "Northern Ireland"

    return region


def parse_date(value):
    """Convert supported date formats to YYYY-MM-DD."""
    formats = ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%Y/%m/%d")

    for date_format in formats:
        try:
            return datetime.strptime(value, date_format).strftime("%Y-%m-%d")
        except (TypeError, ValueError):
            pass

    return value


def clean_premium(value):
    """Remove currency marks, commas, and whitespace from a premium."""
    return re.sub(r"\s+", "", str(value).replace("Â£", "").replace("£", "").replace(",", ""))


def standardize_file(path, mapping_path="config/mapping.json"):
    """Map CSV columns to standard fields and preserve unmapped values."""
    path = Path(path)
    source = pd.read_csv(path, dtype=str, keep_default_na=False)
    lookup = load_mapping(mapping_path)

    result = pd.DataFrame("", index=source.index, columns=STANDARD_COLUMNS)
    extra_info_by_row = [{} for _ in range(len(source))]

    for source_column in source.columns:
        standard_field = lookup.get(normalize(source_column))

        if standard_field:
            result[standard_field] = source[source_column]
        else:
            print(f"Unmapped column: {source_column}")
            for row_number, value in enumerate(source[source_column].tolist()):
                extra_info_by_row[row_number][source_column] = value

    result["region"] = detect_region(path.name)
    result["source_file"] = path.name
    result["extra_info"] = [
        json.dumps(row_extra, ensure_ascii=False) if row_extra else ""
        for row_extra in extra_info_by_row
    ]

    result["policy_type"] = result["policy_type"].map(
        lambda value: value.strip().title()
    )
    result["premium"] = result["premium"].map(clean_premium)
    result["start_date"] = result["start_date"].map(parse_date)

    return result[STANDARD_COLUMNS]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -m src.mapping.standardize <csv-file>"
        )

    standardized = standardize_file(sys.argv[1])
    print(standardized.to_string(index=False))