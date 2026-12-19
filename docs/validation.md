# Policy record validation

This component receives the standardized pandas DataFrame from the mapping step. It checks every row using the rules in `config/rules.json`, returns valid and invalid DataFrames, and creates a per-region processing summary. Run it after column mapping and value standardization so the checks see consistent field names and formats.

## Input and output contract

The agreed input columns are `policy_id`, `customer_id`, `customer_name`, `policy_type`, `premium`, `start_date`, `city`, `region`, `source_file`, and `extra_info`. Input values are strings; an empty string represents a missing value. Dates should already be normalized to `YYYY-MM-DD` where possible, and premium text should have currency symbols and thousands separators removed.

`validate(df)` returns `(valid_df, invalid_df)`:

- `valid_df` keeps the input columns and converts `premium` to a float.
- `invalid_df` keeps the input columns and adds `error_reason`, containing every error for that row joined with `; `.
- The first nonblank occurrence of a policy ID is not rejected as a duplicate. Later rows with that ID receive `Duplicate policy_id`. The first row can still be invalid for another rule.
- An assertion checks that the valid and invalid outputs together contain every input row.

`customer_id`, `city`, `region`, `source_file`, and `extra_info` are not mandatory validation fields. Confirm any change to required fields with the business owner and update the JSON configuration.

## Configured rules

| ID | Check | Configured behavior | Error reason |
|---:|---|---|---|
| 1 | Policy ID required | `policy_id` must not be blank | `Missing policy_id` |
| 2 | Other mandatory fields | `customer_name`, `policy_type`, `premium`, and `start_date` must not be blank | `Missing required field: <field>` |
| 3 | Premium numeric | Premium must be a finite number | `Premium is not numeric` |
| 4 | Premium positive | Premium must be greater than zero | `Premium must be greater than 0` |
| 5 | Start date | Must be a real calendar date in exact `YYYY-MM-DD` format | `Invalid start date` |
| 6 | Policy type | Must be `Property`, `Motor`, `Marine`, `Liability`, or `Travel` | `Unknown policy type` |
| 7 | Policy ID unique | Policy ID must occur only once in the input file | `Duplicate policy_id` |

Rules are stored as JSON metadata so approved values, fields, thresholds, and business-facing messages can be changed without rewriting the row-processing flow. The Python code implements the rule types; it does not hard-code the allowed policy types or threshold.

## Example rejected rows

| Input value | Result | Error reason |
|---|---|---|
| `premium = ABC` | Invalid | `Premium is not numeric` |
| `premium = -500` | Invalid | `Premium must be greater than 0` |
| `policy_id = ""` | Invalid | `Missing policy_id` |
| `policy_type = Pets` | Invalid | `Unknown policy type` |
| `start_date = 2026-13-45` | Invalid | `Invalid start date` |
| A second row with `policy_id = P1006` | Invalid | `Duplicate policy_id` |

A row can have multiple reasons. For example, a row with `policy_type = Pets` and `premium = -500` receives `Unknown policy type; Premium must be greater than 0`. The business user can use the field and reason to correct the source record, then submit it for a new processing run.

## Run it

Run commands from the repository root. With Python 3.11 or later:

```bash
python -m venv .venv
```

On Windows Command Prompt, activate the environment and install the dependencies:

```cmd
.venv\Scripts\activate
python -m pip install pandas pytest
```

Run the hand-made demonstration DataFrame and print its results:

```cmd
python -m src.validation.validate
```

The demo writes per-region CSVs under `output/valid/` and `output/invalid/`, plus `output/summary.csv`. These generated files are ignored by Git.

Run the automated tests:

```cmd
python -m pytest -q
```

When Himanshu's mapping module is ready, call the validator with its DataFrame:

```python
from src.validation.validate import validate, summary, write_outputs

valid_df, invalid_df = validate(standardized_df)
region_summary = summary(valid_df, invalid_df)
write_outputs(valid_df, invalid_df)
```

## Summary and design decisions

The summary reports `region`, `total`, `valid`, `invalid`, and the most frequent individual error reason for each region. Output rows retain their standardized input columns so the AWS and SQL work can store them and trace them to `source_file`.

Validation runs after standardization because one shared rule set can then check every region's data. All applicable rules run for each row so users receive a useful list of corrections at once. Invalid rows are retained with reasons instead of being dropped. Duplicate tracking is scoped to one call to `validate`, which represents one input file/run.

The repository currently has no 100-row sample dataset, so the expected integration result of 82 valid and 18 invalid records (England 24/6, Scotland 25/5, Wales 24/6, Northern Ireland 9/1) still needs to be confirmed when that full sample is connected. The hand-made demonstration data is a small logic check, not a substitute for that integration check.
