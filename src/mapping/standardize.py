import json
import re
from pathlib import Path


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