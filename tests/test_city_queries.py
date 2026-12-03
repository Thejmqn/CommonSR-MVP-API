import json
import os
import unittest
from unittest.mock import patch

from requests import Response

from main import handler


CITY_DATE_FIELDS = {
    "/san-francisco": "requested_datetime",
    "/seattle": "createddate",
    "/baton-rouge": "createdate",
}


def get(path, query_string):
    return handler(
        {
            "version": "2.0",
            "rawQueryString": query_string,
            "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"}},
        },
        {},
    )


class CityQueryTests(unittest.TestCase):
    def test_each_city_applies_url_limit_to_socrata_query(self):
        for path in CITY_DATE_FIELDS:
            for query, expected in [("", 100), ("limit=25", 25), ("limit=1500", 1500)]:
                with self.subTest(path=path, query=query):
                    upstream = Response()
                    upstream.status_code = 200
                    upstream._content = b"[]"
                    with (
                        patch.dict(os.environ, {"SOCOTRA_SECRET": "test-app-token"}),
                        patch("requests.Session.send", return_value=upstream) as send,
                    ):
                        response = get(path, query)

                    self.assertEqual(response["statusCode"], 200)
                    self.assertEqual(json.loads(response["body"])["data"], [])
                    body = json.loads(send.call_args.args[0].body)
                    self.assertTrue(body["query"].endswith(f" LIMIT {expected}"))
                    self.assertNotIn("T00:00:00", body["query"])
                    self.assertEqual(body["page"], {"pageNumber": 1, "pageSize": expected})

    def test_each_city_rejects_invalid_url_limits_before_querying_socrata(self):
        for path in CITY_DATE_FIELDS:
            for value in ("0", "-1", "2.5", "abc"):
                with self.subTest(path=path, value=value), patch("requests.Session.send") as send:
                    response = get(path, f"limit={value}")

                    self.assertEqual(response["statusCode"], 422)
                    self.assertEqual(json.loads(response["body"])["detail"][0]["loc"], ["query", "limit"])
                    send.assert_not_called()

    def test_each_city_filters_by_local_opening_day_before_limiting(self):
        for path, field in CITY_DATE_FIELDS.items():
            with self.subTest(path=path):
                upstream = Response()
                upstream.status_code = 200
                upstream._content = b"[]"
                with (
                    patch.dict(os.environ, {"SOCOTRA_SECRET": "test-app-token"}),
                    patch("requests.Session.send", return_value=upstream) as send,
                ):
                    response = get(path, "date=20240229&limit=25")

                self.assertEqual(response["statusCode"], 200)
                self.assertEqual(json.loads(response["body"])["data"], [])
                body = json.loads(send.call_args.args[0].body)
                self.assertIn(
                    f"AND {field} >= '2024-02-29T00:00:00' AND {field} < '2024-03-01T00:00:00' ORDER BY ",
                    body["query"],
                )
                self.assertTrue(body["query"].endswith(" LIMIT 25"))
                self.assertEqual(body["page"], {"pageNumber": 1, "pageSize": 25})

    def test_each_city_rejects_malformed_or_impossible_dates(self):
        for path in CITY_DATE_FIELDS:
            for date in ("", "2026-11-25", "2026112", "20260229", "20261301"):
                with self.subTest(path=path, date=date), patch("requests.Session.send") as send:
                    response = get(path, f"date={date}")

                    self.assertEqual(response["statusCode"], 422)
                    self.assertEqual(json.loads(response["body"])["detail"][0]["loc"], ["query", "date"])
                    send.assert_not_called()
