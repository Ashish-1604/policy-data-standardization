-- =========================================================
-- Binary Beasts: Policy database schemas (Amazon Athena)
-- S3 layout: each region's CSV in its own folder:
--   s3://binary-beasts-policy-1604/raw/england/England_Policies.csv
--   s3://binary-beasts-policy-1604/raw/scotland/Scotland_Policies.csv
--   s3://binary-beasts-policy-1604/raw/wales/Wales_Policies.csv
--   s3://binary-beasts-policy-1604/raw/northern_ireland/NorthernIreland_Policies.csv
-- Run ONE statement at a time in the Athena query editor.
-- =========================================================

-- 1) Database
CREATE DATABASE IF NOT EXISTS policy_db;

-- 2) RAW source schemas (one per region, all STRING = exactly as received)
CREATE EXTERNAL TABLE IF NOT EXISTS policy_db.raw_england (
  PolicyID string, CustomerID string, CustomerName string, PolicyType string,
  Premium string, StartDate string, EndDate string, BrokerName string,
  Currency string, PolicyStatus string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://binary-beasts-policy-1604/raw/england/'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS policy_db.raw_scotland (
  Customer_Name string, Policy_Number string, Premium_Amount string,
  Insurance_Type string, Effective_Date string, City string, Postcode string,
  Expiry_Date string, Agent_Code string, Payment_Frequency string,
  Risk_Score string, Sales_Channel string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://binary-beasts-policy-1604/raw/scotland/'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS policy_db.raw_wales (
  PolicyNo string, InsuredName string, PolicyCategory string,
  AnnualPremium string, CommencementDate string, County string,
  RenewalDate string, PreferredLanguage string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://binary-beasts-policy-1604/raw/wales/'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS policy_db.raw_northern_ireland (
  Ref_No string, Start_On string, Holder string, Cover_Type string,
  Yearly_Cost string, Town string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://binary-beasts-policy-1604/raw/northern_ireland/'
TBLPROPERTIES ('skip.header.line.count'='1');

-- 3) STANDARD schema: valid and invalid outputs (written by Lambda as CSV)
CREATE EXTERNAL TABLE IF NOT EXISTS policy_db.policies_valid (
  policy_id string, customer_id string, customer_name string,
  policy_type string, premium string, start_date string, city string,
  region string, source_file string, extra_info string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://binary-beasts-policy-1604/valid/'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS policy_db.policies_invalid (
  policy_id string, customer_id string, customer_name string,
  policy_type string, premium string, start_date string, city string,
  region string, source_file string, extra_info string, error_reason string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://binary-beasts-policy-1604/invalid/'
TBLPROPERTIES ('skip.header.line.count'='1');

-- Typed view for reports (OpenCSVSerde reads strings; cast here)
CREATE OR REPLACE VIEW policy_db.v_policies AS
SELECT policy_id, customer_id, customer_name, policy_type,
       CAST(premium AS decimal(12,2)) AS premium,
       CAST(start_date AS date)       AS start_date,
       city, region, source_file
FROM policy_db.policies_valid;
