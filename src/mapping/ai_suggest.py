"""Suggest source-column mappings; suggestions always need human approval."""

import difflib
import json
import os
import re
import urllib.error
import urllib.request


def normalize(name):
    """Lowercase a name and remove spaces, underscores, and hyphens."""
    return re.sub(r"[\s_-]+", "", str(name)).lower()


def _difflib_suggestions(unknown_columns, standard_fields):
    """Suggest close field names, or None when there is no close match."""
    normalized_fields = {
        normalize(field): field for field in standard_fields
    }
    suggestions = {}

    for column in unknown_columns:
        matches = difflib.get_close_matches(
            normalize(column),
            list(normalized_fields),
            n=1,
            cutoff=0.45,
        )
        suggestions[column] = normalized_fields[matches[0]] if matches else None

    return suggestions


def suggest_mapping(unknown_columns, standard_fields):
    """Suggest mappings with Gemini, or use difflib when no key is set."""
    api_key = os.environ.get("GEMINI_API_KEY")

    if not api_key:
        return _difflib_suggestions(unknown_columns, standard_fields)

    prompt = f"""
Map each source column to one allowed standard field, or null if uncertain.
Return only a JSON object from source column to standard field or null.

Source columns: {json.dumps(unknown_columns)}
Allowed standard fields: {json.dumps(standard_fields)}

Example response:
{{"Ref_No": "policy_id", "Unknown": null}}
"""
    request_body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-3.8-flash:generateContent",
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response_data = json.loads(response.read().decode("utf-8"))

        answer = response_data["candidates"][0]["content"]["parts"][0]["text"]
        ai_suggestions = json.loads(answer)

        if not isinstance(ai_suggestions, dict):
            raise ValueError("Gemini response was not a JSON object.")

        allowed_fields = set(standard_fields)
        validated = {}
        for column in unknown_columns:
            suggested_field = ai_suggestions.get(column)
            validated[column] = (
                suggested_field
                if isinstance(suggested_field, str)
                and suggested_field in allowed_fields
                else None
            )
        return validated
    except (
        urllib.error.URLError,
        TimeoutError,
        KeyError,
        IndexError,
        ValueError,
    ) as error:
        print(f"Gemini suggestion failed; using difflib instead: {error}")
        return _difflib_suggestions(unknown_columns, standard_fields)


if __name__ == "__main__":
    unknown_columns = [
        "Ref_No",
        "Start_On",
        "Holder",
        "Cover_Type",
        "Yearly_Cost",
        "Town",
    ]
    standard_fields = [
        "policy_id",
        "customer_id",
        "customer_name",
        "policy_type",
        "premium",
        "start_date",
        "city",
    ]

    suggestions = suggest_mapping(unknown_columns, standard_fields)
    print("Suggestions (review before editing mapping.json):")
    print(json.dumps(suggestions, indent=2))
