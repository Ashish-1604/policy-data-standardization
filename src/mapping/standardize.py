import json
import re
from pathlib import Path

import pandas as pd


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


def detect_region(filename):
    """Get a readable region name from a policy filename."""
    region = Path(filename).stem

    if region.lower().endswith("_policies"):
        region = region[:-len("_policies")]

    region = region.replace("_", " ")

    if region.lower() == "northernireland":
        return "Northern Ireland"

    return region


def standardize_file(path, mapping_path="config/mapping.json"):
    """Map CSV columns to standard fields by column name."""
    path = Path(path)
    source = pd.read_csv(path, dtype=str, keep_default_na=False)
    lookup = load_mapping(mapping_path)

    result = pd.DataFrame("", index=source.index, columns=STANDARD_COLUMNS)

    for source_column in source.columns:
        standard_field = lookup.get(normalize(source_column))

        if standard_field:
            result[standard_field] = source[source_column]
        else:
            print(f"Unmapped column: {source_column}")

    result["region"] = detect_region(path.name)
    result["source_file"] = path.name

    return result[STANDARD_COLUMNS]