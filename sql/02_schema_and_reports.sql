-- Binary Beasts: Athena queries to show schemas and reports
-- 4) SHOW THE SCHEMAS (for the panel)
SHOW TABLES IN policy_db;
DESCRIBE policy_db.raw_england;
DESCRIBE policy_db.raw_scotland;
DESCRIBE policy_db.raw_wales;
DESCRIBE policy_db.policies_valid;
SHOW CREATE TABLE policy_db.raw_scotland;

-- All schemas side by side in one result
SELECT table_name, ordinal_position, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'policy_db'
ORDER BY table_name, ordinal_position;

-- Column count per table (England 10, Scotland 12, Wales 8, NI 6)
SELECT table_name, COUNT(*) AS column_count
FROM information_schema.columns
WHERE table_schema = 'policy_db'
GROUP BY table_name ORDER BY table_name;

-- 5) PEEK AT RAW DATA
SELECT * FROM policy_db.raw_england  LIMIT 5;
SELECT * FROM policy_db.raw_scotland LIMIT 5;
SELECT * FROM policy_db.raw_wales    LIMIT 5;

-- Rows per region (raw)
SELECT 'England' AS region, COUNT(*) AS rows FROM policy_db.raw_england
UNION ALL SELECT 'Scotland', COUNT(*) FROM policy_db.raw_scotland
UNION ALL SELECT 'Wales', COUNT(*) FROM policy_db.raw_wales
UNION ALL SELECT 'Northern Ireland', COUNT(*) FROM policy_db.raw_northern_ireland;

-- 6) SUMMARY REPORT (after Lambda has run)
SELECT region,
       SUM(CASE WHEN status='valid' THEN 1 ELSE 0 END)   AS valid_rows,
       SUM(CASE WHEN status='invalid' THEN 1 ELSE 0 END) AS invalid_rows,
       COUNT(*) AS total_rows
FROM (SELECT region, 'valid' AS status FROM policy_db.policies_valid
      UNION ALL
      SELECT region, 'invalid' FROM policy_db.policies_invalid)
GROUP BY region ORDER BY region;

-- Top error reasons
SELECT error_reason, COUNT(*) AS cnt
FROM policy_db.policies_invalid
GROUP BY error_reason ORDER BY cnt DESC;

-- Premium by region and policy type
SELECT region, policy_type, COUNT(*) AS policies, SUM(premium) AS total_premium
FROM policy_db.v_policies
GROUP BY region, policy_type ORDER BY region, total_premium DESC;
