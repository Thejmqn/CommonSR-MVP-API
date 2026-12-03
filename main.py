import re
from datetime import date as CalendarDate

from fastapi import FastAPI, HTTPException
from mangum import Mangum
from requests.exceptions import RequestException

from baton_rouge311 import convert_baton_rouge_results, fetch_latest_requests as fetch_baton_rouge_requests
from common_sr import convert_sf_results
from seattle311 import convert_seattle_results, fetch_latest_requests as fetch_seattle_requests
from sf311 import fetch_latest_requests
from soda3 import DEFAULT_LIMIT


app = FastAPI()
handler = Mangum(app)


def validate_result_limit(limit: int) -> None:
    if limit < 1:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": ["query", "limit"], "msg": "Limit must be at least 1.", "type": "value_error"}],
        )


def parse_request_date(value: str | None) -> CalendarDate | None:
    if value is None:
        return None
    if re.fullmatch(r"[0-9]{8}", value):
        try:
            return CalendarDate.fromisoformat(value)
        except ValueError:
            pass
    raise HTTPException(
        status_code=422,
        detail=[{"loc": ["query", "date"], "msg": "Use a valid date in YYYYMMDD format.", "type": "value_error"}],
    )


@app.get("/")
async def root():
    return {"message": "Server is online"}

@app.get("/san-francisco")
def san_francisco_requests(limit: int = DEFAULT_LIMIT, date: str | None = None):
    """Return the latest SF 311 cases in CommonSR format."""
    validate_result_limit(limit)
    opened_on = parse_request_date(date)
    try:
        return convert_sf_results(fetch_latest_requests(limit, opened_on=opened_on))
    except RequestException as exc:
        raise HTTPException(status_code=502, detail="Unable to retrieve SF 311 requests") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Unable to convert SF 311 requests") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Unable to load SF mappings") from exc

@app.get("/seattle")
def seattle_requests(limit: int = DEFAULT_LIMIT, date: str | None = None):
    """Return the latest Seattle service requests in CommonSR format."""
    validate_result_limit(limit)
    opened_on = parse_request_date(date)
    try:
        return convert_seattle_results(fetch_seattle_requests(limit, opened_on=opened_on))
    except RequestException as exc:
        raise HTTPException(status_code=502, detail="Unable to retrieve Seattle requests") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Unable to convert Seattle requests") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Unable to load Seattle mappings") from exc


@app.get("/baton-rouge")
def baton_rouge_requests(limit: int = DEFAULT_LIMIT, date: str | None = None):
    """Return the latest Baton Rouge service requests in CommonSR format."""
    validate_result_limit(limit)
    opened_on = parse_request_date(date)
    try:
        return convert_baton_rouge_results(fetch_baton_rouge_requests(limit, opened_on=opened_on))
    except RequestException as exc:
        raise HTTPException(status_code=502, detail="Unable to retrieve Baton Rouge requests") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Unable to convert Baton Rouge requests") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Unable to load Baton Rouge mappings") from exc


# 1. SF - https://data.sf.gov/City-Infrastructure/311-Cases/vw6y-z8j6/data_preview
# 2. Seattle - https://data.seattle.gov/City-Administration/Customer-Service-Requests/5ngg-rpne/data_preview
# 3. Baton Rouge - https://data.brla.gov/Government/311-Citizen-Requests-for-Service/7ixm-mnvx/data_preview
