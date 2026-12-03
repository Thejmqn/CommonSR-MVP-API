"""Read records from Socrata's SODA 3.0 query API."""

import os
from datetime import date, timedelta

import requests
from requests.exceptions import HTTPError, RequestException


DEFAULT_LIMIT = 100


def opening_day_filter(field: str, day: date | None) -> str:
    """Add city-local midnight bounds for a floating timestamp column."""
    if day is None:
        return ""
    start = f"AND {field} >= '{day.isoformat()}T00:00:00' "
    if day == date.max:
        return start + f"AND {field} <= '{day.isoformat()}T23:59:59.999' "
    end = day + timedelta(days=1)
    return start + f"AND {field} < '{end.isoformat()}T00:00:00' "


def query_records(url: str, soql: str, source: str, *, limit: int) -> list[dict]:
    if type(limit) is not int or limit < 1:
        raise ValueError("The result limit must be a positive integer.")

    token = os.environ.get("SOCOTRA_SECRET", "").strip()
    if not token:
        raise RequestException("Set SOCOTRA_SECRET to a valid Socrata application token.")

    response = requests.post(
        url,
        headers={"Accept": "application/json", "X-App-Token": token},
        json={
            "query": f"{soql} LIMIT {limit}",
            "page": {"pageNumber": 1, "pageSize": limit},
            "includeSystem": False,
            "includeSynthetic": False,
        },
        timeout=60,
    )
    if response.status_code in (401, 403):
        raise HTTPError(
            f"{source} SODA 3.0 denied the request (HTTP {response.status_code}). Check SOCOTRA_SECRET.",
            response=response,
        )
    response.raise_for_status()
    records = response.json()
    if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
        raise RequestException(f"{source} SODA 3.0 returned an unexpected JSON response.")
    return records
