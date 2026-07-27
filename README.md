# Data engineer lab 2.0 test task

## What is included
- Docker Compose for ClickHouse
- Python loader that downloads astronaut data, retries transient failures with exponential backoff, and writes raw JSON into ClickHouse
- ClickHouse schema with raw table, parsed table, and materialized view
- dbt project with a simple model for aggregated people data

## Run
1. Start Docker Desktop and then run:
   `docker compose up -d`
2. Install Python dependencies:
   `pip install -r requirements.txt`
3. Run the loader:
   `python scripts/loader.py`
4. Run dbt:
   `dbt deps`
   `dbt run --profiles-dir .`

## Notes
- The loader uses only INSERTs into ClickHouse for raw data.
- Deduplication is handled by the `ReplacingMergeTree` table and `OPTIMIZE TABLE ... FINAL`.
- The parsed view is implemented with a materialized view that reads from the raw table and populates the parsed `people` table.
