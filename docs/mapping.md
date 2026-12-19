# Mapping and standardization

## What it does

The mapping step converts policy CSV columns into one standard DataFrame. Source names are matched through config/mapping.json, not by column position. This lets regions use different names and column orders without writing a separate converter for each region.

The output columns, in order, are:

policy_id, customer_id, customer_name, policy_type, premium, start_date, city, region, source_file, extra_info

Unmapped source columns are retained in extra_info as a JSON object for each row. Missing standard fields are empty strings. The standardizer keeps every input row so the validation step can decide which records are valid.

## Install and run

From the repository root:

    python -m pip install pandas pytest
    python -m src.mapping.standardize data/Scotland_Policies.csv

The command prints the standardized table. The sample CSV files should be placed in the data folder.

Run the mapping tests with:

    python -m pytest tests/test_mapping.py

## Example

Input columns:

    Customer_Name,Policy_Number,Premium_Amount,Insurance_Type,Effective_Date,City
    Maya Singh,SC-100,"1,800",motor,15/01/2026,Edinburgh

The standardizer maps by column name and converts values to:

    policy_id=SC-100
    customer_name=Maya Singh
    policy_type=Motor
    premium=1800
    start_date=2026-01-15
    city=Edinburgh
    region=Scotland

Other standard fields are empty strings when the input does not contain a matching source column.

## Design choices

- Metadata-driven mapping: aliases are stored in JSON, so a new region can be added by updating configuration.
- Name matching: normalized names are used instead of column positions, so shuffled columns still work.
- Read as strings: identifiers and values such as leading-zero policy numbers are preserved until cleaning.
- Keep original rows and extra values: validation owns valid/invalid decisions; unmapped source data is retained in extra_info.
- Safe AI suggestions: ai_suggest.py sends column names only to Gemini. It reads GEMINI_API_KEY from the environment, validates returned fields against the allowed schema, and never edits the mapping config. A person reviews and applies suggestions. Without a key, it falls back to difflib.
- Simple cleaning: supported dates become YYYY-MM-DD; invalid date text is left unchanged for validation. Premium currency symbols, commas, and whitespace are removed; other text is preserved.

To use the Gemini suggestion demo, set GEMINI_API_KEY in your environment and run:

    python -m src.mapping.ai_suggest

Do not put the key in source code or commit it. If the variable is unset, the demo uses the difflib fallback.
