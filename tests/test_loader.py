import unittest
from unittest.mock import patch

from scripts.loader import RetryableRequestError, fetch_with_retries


class LoaderTests(unittest.TestCase):
    def test_fetch_with_retries_retries_and_succeeds(self):
        calls = {"count": 0}

        def fake_fetch(url, timeout):
            calls["count"] += 1
            if calls["count"] < 3:
                raise RetryableRequestError("429 Too Many Requests")
            return {"message": "success"}

        with patch("scripts.loader._fetch_url", side_effect=fake_fetch), patch("scripts.loader.time.sleep") as sleep_mock:
            result = fetch_with_retries("https://example.test", timeout=1.0, max_attempts=5)

        self.assertEqual(result["message"], "success")
        self.assertEqual(calls["count"], 3)
        self.assertEqual(sleep_mock.call_count, 2)

    def test_fetch_with_retries_raises_after_exhausting_attempts(self):
        with patch("scripts.loader._fetch_url", side_effect=RetryableRequestError("503 Service Unavailable")), patch("scripts.loader.time.sleep"):
            with self.assertRaisesRegex(RuntimeError, "Failed after 5 attempts"):
                fetch_with_retries("https://example.test", timeout=1.0, max_attempts=5)


if __name__ == "__main__":
    unittest.main()
