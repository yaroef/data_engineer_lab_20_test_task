import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class RetryableRequestError(Exception):
    """Raised when the upstream service returns a retryable error."""


DEFAULT_URL = os.getenv("ASTROS_URL", "http://api.open-notify.org/astros.json")
CLICKHOUSE_URL = os.getenv("CLICKHOUSE_URL", "http://localhost:8123")
CLICKHOUSE_USER = os.getenv("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "password123")
CLICKHOUSE_DB = os.getenv("CLICKHOUSE_DB", "analytics")


def _fetch_url(url, timeout):
    request = Request(url, headers={"User-Agent": "copilot-loader/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        if exc.code in {429, 500, 502, 503, 504}:
            raise RetryableRequestError(f"{exc.code}: {body}") from exc
        raise RuntimeError(f"Request failed with status {exc.code}: {body}") from exc
    except URLError as exc:
        raise RetryableRequestError(f"Network error: {exc}") from exc


def fetch_with_retries(url, timeout=5.0, max_attempts=5):
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            return _fetch_url(url, timeout)
        except (RetryableRequestError, TimeoutError, ConnectionError) as exc:
            last_error = exc
            if attempt == max_attempts:
                raise RuntimeError(f"Failed after {max_attempts} attempts") from exc
            delay = min(2 ** (attempt - 1), 30)
            time.sleep(delay)

    if last_error is not None:
        raise RuntimeError(f"Failed after {max_attempts} attempts") from last_error
    raise RuntimeError(f"Failed after {max_attempts} attempts")


def _clickhouse_request(query, payload=None):
    data = query.encode("utf-8")

    if payload is not None:
        data += payload

    request = Request(
        f"{CLICKHOUSE_URL}/?database={CLICKHOUSE_DB}",
        data=data,
        headers={
            "Content-Type": "text/plain; charset=utf-8",
            "X-ClickHouse-User": CLICKHOUSE_USER,
            "X-ClickHouse-Key": CLICKHOUSE_PASSWORD,
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=20) as response:
            response.read()
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"ClickHouse request failed: {exc.code} {body}") from exc


def init_clickhouse_schema():
    statements = [
        f"CREATE DATABASE IF NOT EXISTS {CLICKHOUSE_DB}",
        """
        CREATE TABLE IF NOT EXISTS analytics.raw_people (
            payload String
        ) ENGINE = MergeTree()
        ORDER BY tuple()
        """,
        """
        CREATE TABLE IF NOT EXISTS analytics.people (
            craft String,
            name String,
            _inserted_at DateTime
        ) ENGINE = ReplacingMergeTree(_inserted_at)
        ORDER BY (craft, name)
        """,
        """
        CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.people_mv
        TO analytics.people
        AS
        SELECT
            JSONExtractString(item, 'craft') AS craft,
            JSONExtractString(item, 'name') AS name,
            now() AS _inserted_at
        FROM analytics.raw_people
        ARRAY JOIN JSONExtractArrayRaw(payload, 'people') AS item
        """,
    ]
    for statement in statements:
        _clickhouse_request(statement.strip())


def insert_raw_payload(payload):
    body = json.dumps({"payload": payload}).encode("utf-8")
    query = "INSERT INTO analytics.raw_people FORMAT JSONEachRow\n"
    _clickhouse_request(query, body)


def load_people_to_clickhouse(url=DEFAULT_URL):
    data = fetch_with_retries(url)
    if not isinstance(data, dict) or "people" not in data:
        raise ValueError("Unexpected payload format")

    init_clickhouse_schema()
    insert_raw_payload(json.dumps(data))
    _clickhouse_request("OPTIMIZE TABLE analytics.people FINAL")
    return data


if __name__ == "__main__":
    load_people_to_clickhouse()
