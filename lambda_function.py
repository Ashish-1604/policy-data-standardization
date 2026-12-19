"""AWS Lambda: runs when a CSV lands in s3://BUCKET/raw/<region>/.
Calls Himanshu's mapping + Sumit's validation, writes results back to S3."""
import os, json, urllib.parse
import boto3
from src.mapping.standardize import standardize_file
from src.validation.validate import validate

s3 = boto3.client("s3")

def lambda_handler(event, context):
    rec = event["Records"][0]["s3"]
    bucket = rec["bucket"]["name"]
    key = urllib.parse.unquote_plus(rec["object"]["key"])
    name = os.path.basename(key)
    local = f"/tmp/{name}"
    s3.download_file(bucket, key, local)
    print(json.dumps({"step": "downloaded", "file": key}))

    df = standardize_file(local, mapping_path="config/mapping.json")
    valid_df, invalid_df = validate(df, rules_path="config/rules.json")
    assert len(df) == len(valid_df) + len(invalid_df), "row lost!"

    base = name.replace(".csv", "")
    valid_df.to_csv(f"/tmp/{base}_valid.csv", index=False)
    invalid_df.to_csv(f"/tmp/{base}_invalid.csv", index=False)
    s3.upload_file(f"/tmp/{base}_valid.csv", bucket, f"valid/{base}_valid.csv")
    s3.upload_file(f"/tmp/{base}_invalid.csv", bucket, f"invalid/{base}_invalid.csv")

    summary = {"file": name, "total": len(df), "valid": len(valid_df), "invalid": len(invalid_df)}
    s3.put_object(Bucket=bucket, Key=f"reports/{base}_summary.json", Body=json.dumps(summary))
    print(json.dumps({"step": "done", **summary}))
    return summary
