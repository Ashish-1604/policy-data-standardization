# Policy Data Standardization

**Team Binary Beasts**

Each UK region sends insurance policy data in its own CSV format. This project turns them all into **one standard format**, separates good rows from bad rows, and makes the result easy to query. It runs on AWS without any servers to manage.

## The problem

The same information has a different name in every region:

| Standard field | England | Scotland | Wales | Northern Ireland |
|---|---|---|---|---|
| `policy_id` | PolicyID | Policy_Number | PolicyNo | Ref_No |
| `premium` | Premium | Premium_Amount | AnnualPremium | Yearly_Cost |
| `start_date` | StartDate (`2026-01-01`) | Effective_Date (`15/01/2026`) | CommencementDate (`01-Mar-2026`) | Start_On (`2026/11/12`) |

Some rows also have mistakes, such as a missing name, a negative premium or a repeated policy ID.

## Architecture

```mermaid
flowchart LR
    A[Region CSV] --> B[S3 raw/]
    B -->|upload starts it| D
    M[config/mapping.json] --> D
    R[config/rules.json] --> E
    subgraph C[Lambda policy-processor]
        D[Map and standardize] --> E[Validate]
    end
    E --> F[S3 valid/]
    E --> G[S3 invalid/]
    E --> H[S3 reports/]
    F --> I[Athena SQL]
    G --> I
```

1. A CSV is uploaded to `raw/<region>/` in S3.
2. The upload starts the Lambda function.
3. Lambda renames the columns, cleans dates and premiums, and checks every row.
4. Good rows go to `valid/`. Bad rows go to `invalid/` with an `error_reason`. Counts go to `reports/`.
5. Athena runs SQL directly on these files.

## Main idea: metadata-driven

The column names and rules are in JSON files, not in the Python code.

- **`config/mapping.json`**: which source column names mean which standard field
- **`config/rules.json`**: which checks to run

To support a new region with new column names, we add the names to `mapping.json`. The processing code stays the same. Northern Ireland was added this way.

## Standard schema

| Field | Meaning |
|---|---|
| `policy_id` | Policy number |
| `customer_id` | Customer number (empty if the region does not send it) |
| `customer_name` | Customer name |
| `policy_type` | Property, Motor, Marine, Liability or Travel |
| `premium` | Policy price |
| `start_date` | Start date as `YYYY-MM-DD` |
| `city` | City (empty if not sent) |
| `region` | Taken from the file name |
| `source_file` | Original file name |
| `extra_info` | All other columns, kept as JSON so no data is lost |

## Validation rules

| Check | Error message |
|---|---|
| Policy ID is present | `Missing policy_id` |
| Name, type, premium and start date are present | `Missing required field: ...` |
| Premium is a number | `Premium is not numeric` |
| Premium is more than 0 | `Premium must be greater than 0` |
| Start date is a real date | `Invalid start date` |
| Policy type is in the allowed list | `Unknown policy type` |
| Policy ID is not repeated in the file | `Duplicate policy_id` |

A row can have more than one error. The code also checks that valid + invalid = total, so no row is lost.

## Results

Counts from Athena, using the sample files in `data/`:

| Region | Total | Valid | Invalid |
|---|---|---|---|
| England | 30 | 24 | 6 |
| Scotland | 30 | 25 | 5 |
| Wales | 30 | 24 | 6 |
| Northern Ireland, before mapping | 10 | 0 | 10 |
| **Northern Ireland, after mapping** | 10 | **9** | **1** |

The one bad Northern Ireland row has a premium of `-200`.

## Project structure

```text
config/               mapping.json and rules.json
data/                 sample CSV for each region
docs/                 more detail on mapping and validation
infra/                IAM policies and S3 trigger config
sql/                  Athena tables and report queries
src/mapping/          standardize.py and ai_suggest.py
src/validation/       validate.py
tests/                pytest tests
lambda_function.py    AWS Lambda entry point
```

## Run locally

```bash
python -m pip install pandas pytest
python -m pytest tests
python -m src.mapping.standardize data/Scotland_Policies.csv
```

## Run on AWS

Region: `ap-south-1`. Lambda: Python 3.12, handler `lambda_function.lambda_handler`, with the `AWSSDKPandas-Python312` layer. The role uses `infra/trust-policy.json`, `infra/s3-policy.json` and `AWSLambdaBasicExecutionRole`.

With the bucket, role and function already created:

```bash
# 1. Package the code and update the Lambda
zip -r lambda.zip lambda_function.py src config
aws lambda update-function-code --function-name policy-processor --zip-file fileb://lambda.zip

# 2. Connect S3 to the Lambda (S3 also needs permission to invoke it)
aws s3api put-bucket-notification-configuration --bucket binary-beasts-policy-1604 --notification-configuration file://infra/s3-trigger.json

# 3. Upload a file. This starts the pipeline.
aws s3 cp data/England_Policies.csv s3://binary-beasts-policy-1604/raw/england/
```

Then run `sql/01_create_tables.sql` in Athena, one statement at a time, followed by the reports in `sql/02_schema_and_reports.sql`.

## How we used AI

- **In the project:** `src/mapping/ai_suggest.py` suggests a standard field for unknown columns. With a `GEMINI_API_KEY` it asks Gemini and sends only column names, never customer data. Without a key it uses simple text matching, which finds fewer matches. It never changes the mapping by itself.
- **Northern Ireland:** the new column names were suggested by an AI assistant (Claude), added to `mapping.json`, and checked with tests and real results.
- **As a coding assistant:** AI helped with code, AWS setup and documentation.

## Team

| Member | Work |
|---|---|
| **Ashish** (lead) | AWS (S3, Lambda, IAM, Athena), SQL, README |
| **Himanshu** ([Zeer0us](https://github.com/Zeer0us)) | Mapping, standardization, AI suggestions |
| **Sumit** ([SASMAL100](https://github.com/SASMAL100)) | Validation rules and error reasons |

## Future improvements

- A small web page to upload files and see results
- An approval screen for AI column suggestions
- An alert when a file has too many bad rows
- Automatic tests and deployment with GitHub Actions
- Parquet files for faster and cheaper queries on large data
