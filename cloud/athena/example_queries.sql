-- Example Athena queries for database fastq_db, table processed.
-- Set the query result location to s3://<your-results-bucket>/athena-results/ first.

-- 1. Peek at the data
SELECT * FROM fastq_db.processed LIMIT 10;

-- 2. Summary per file: reads, total bases, mean read quality
SELECT
    file,
    COUNT(*)                      AS reads,
    SUM(length)                   AS total_bases,
    ROUND(AVG(avg_q_score), 2)    AS avg_read_q
FROM fastq_db.processed
GROUP BY file
ORDER BY file;

-- 3. Reads with the most low-quality bases
SELECT file, read_number, length, avg_q_score, low_quality_count, low_quality_pct
FROM fastq_db.processed
ORDER BY low_quality_pct DESC
LIMIT 10;

-- 4. Reads whose mean quality is below Q30
SELECT file, read_number, avg_q_score
FROM fastq_db.processed
WHERE avg_q_score < 30
ORDER BY avg_q_score;

-- 5. Overall totals across every file
SELECT COUNT(*) AS reads, SUM(length) AS total_bases
FROM fastq_db.processed;
