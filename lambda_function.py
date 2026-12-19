"""AWS Lambda: runs when a CSV lands in s3://BUCKET/raw/<region>/.
Calls Himanshu's mapping + Sumit's validation, writes results back to S3."""
import os, json, tempfile, urllib.parse
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from src.mapping.standardize import standardize_file
from src.validation.validate import validate

s3 = boto3.client("s3", config=Config(connect_timeout=5, read_timeout=20))

def lambda_handler(event, context):
    rec = event["Records"][0]["s3"]
    bucket = rec["bucket"]["name"]
    key = urllib.parse.unquote_plus(rec["object"]["key"])
    name = os.path.basename(key)
    # Only use the bucket if it belongs to our own AWS account
    account_id = context.invoked_function_arn.split(":")[4]
    owner = {"ExpectedBucketOwner": account_id}

    try:
        # Private temp folder, deleted automatically at the end
        with tempfile.TemporaryDirectory() as tmp:
            local = os.path.join(tmp, name)
            s3.download_file(bucket, key, local, ExtraArgs=owner)
            print(json.dumps({"step": "downloaded", "file": key}))

            df = standardize_file(local, mapping_path="config/mapping.json")
            valid_df, invalid_df = validate(df, rules_path="config/rules.json")
            assert len(df) == len(valid_df) + len(invalid_df), "row lost!"

            base = name.replace(".csv", "")
            valid_path = os.path.join(tmp, f"{base}_valid.csv")
            invalid_path = os.path.join(tmp, f"{base}_invalid.csv")
            valid_df.to_csv(valid_path, index=False)
            invalid_df.to_csv(invalid_path, index=False)
            s3.upload_file(valid_path, bucket, f"valid/{base}_valid.csv", ExtraArgs=owner)
            s3.upload_file(invalid_path, bucket, f"invalid/{base}_invalid.csv", ExtraArgs=owner)

        summary = {"file": name, "total": len(df), "valid": len(valid_df), "invalid": len(invalid_df)}
        s3.put_object(Bucket=bucket, Key=f"reports/{base}_summary.json",
                      Body=json.dumps(summary), ExpectedBucketOwner=account_id)
    except ClientError as error:
        print(json.dumps({"step": "s3_error", "file": key, "error": str(error)}))
        raise

    print(json.dumps({"step": "done", **summary}))
    return summary
