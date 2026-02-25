"""Enhetstester för BorsdataClient.

Testar att klienten:
- Skickar rätt HTTP-anrop med API-nyckel
- Parsar JSON korrekt till Pydantic-modeller
- Filtrerar svenska instrument korrekt
- Hanterar HTTP-fel med BorsdataAPIError
"""

import json
import sys
from pathlib import Path

import pytest
import respx
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from stock_agent.api.borsdata.client import BorsdataClient, BorsdataAPIError

BASE = "https://apiservice.borsdata.se/v1"
FAKE_KEY = "test_key_123"


@pytest.fixture
def client():
    return BorsdataClient(api_key=FAKE_KEY, base_url=BASE)


# ---------------------------------------------------------------------------
# Fixtures – exempeldata
# ---------------------------------------------------------------------------

COUNTRIES_JSON = {
    "countries": [
        {"id": 1, "name": "Sverige"},
        {"id": 2, "name": "Norge"},
    ]
}

MARKETS_JSON = {
    "markets": [
        {"id": 1, "name": "Large Cap", "countryId": 1, "exchangeId": 1},
        {"id": 3, "name": "First North", "countryId": 1, "exchangeId": 1},
        {"id": 10, "name": "Oslo Børs", "countryId": 2, "exchangeId": 2},
    ]
}

EXCHANGES_JSON = {
    "exchanges": [
        {"id": 1, "name": "Nasdaq Stockholm", "countryId": 1},
        {"id": 2, "name": "Oslo Børs", "countryId": 2},
    ]
}

SECTORS_JSON = {
    "sectors": [
        {"id": 10, "name": "Finans"},
        {"id": 20, "name": "Teknik"},
    ]
}

BRANCHES_JSON = {
    "branches": [
        {"id": 101, "name": "Banker", "sectorId": 10},
        {"id": 201, "name": "Mjukvara", "sectorId": 20},
    ]
}

INSTRUMENTS_JSON = {
    "instruments": [
        {
            "insId": 3,
            "name": "Investor B",
            "urlName": "investor-b",
            "instrument": 1,
            "isin": "SE0015811955",
            "ticker": "INVE B",
            "yahoo": "INVE-B.ST",
            "sectorId": 10,
            "marketId": 1,
            "branchId": 101,
            "countryId": 1,
            "listingDate": "1987-01-02",
            "stockPriceLastUpdated": "2024-01-15T17:30:00",
        },
        {
            "insId": 9999,
            "name": "Norsk Hydro",
            "urlName": "norsk-hydro",
            "instrument": 1,
            "isin": "NO0005052605",
            "ticker": "NHY",
            "yahoo": "NHY.OL",
            "sectorId": None,
            "marketId": 10,
            "branchId": None,
            "countryId": 2,  # Norge
            "listingDate": None,
            "stockPriceLastUpdated": None,
        },
    ]
}


# ---------------------------------------------------------------------------
# Tester
# ---------------------------------------------------------------------------


@respx.mock
def test_get_countries(client):
    respx.get(f"{BASE}/countries").mock(
        return_value=httpx.Response(200, json=COUNTRIES_JSON)
    )
    countries = client.get_countries()
    assert len(countries) == 2
    assert countries[0].name == "Sverige"
    assert countries[0].id == 1


@respx.mock
def test_get_markets(client):
    respx.get(f"{BASE}/markets").mock(
        return_value=httpx.Response(200, json=MARKETS_JSON)
    )
    markets = client.get_markets()
    assert len(markets) == 3
    assert markets[0].exchange_id == 1


@respx.mock
def test_get_exchanges(client):
    respx.get(f"{BASE}/exchanges").mock(
        return_value=httpx.Response(200, json=EXCHANGES_JSON)
    )
    exchanges = client.get_exchanges()
    assert len(exchanges) == 2
    assert exchanges[0].name == "Nasdaq Stockholm"


@respx.mock
def test_get_sectors(client):
    respx.get(f"{BASE}/sectors").mock(
        return_value=httpx.Response(200, json=SECTORS_JSON)
    )
    sectors = client.get_sectors()
    assert len(sectors) == 2


@respx.mock
def test_get_branches(client):
    respx.get(f"{BASE}/branches").mock(
        return_value=httpx.Response(200, json=BRANCHES_JSON)
    )
    branches = client.get_branches()
    assert len(branches) == 2
    assert branches[0].sector_id == 10


@respx.mock
def test_get_instruments(client):
    respx.get(f"{BASE}/instruments").mock(
        return_value=httpx.Response(200, json=INSTRUMENTS_JSON)
    )
    instruments = client.get_instruments()
    assert len(instruments) == 2
    investor = instruments[0]
    assert investor.ins_id == 3
    assert investor.ticker == "INVE B"
    assert investor.isin == "SE0015811955"
    assert investor.country_id == 1


@respx.mock
def test_get_swedish_instruments_filters_correctly(client):
    respx.get(f"{BASE}/instruments").mock(
        return_value=httpx.Response(200, json=INSTRUMENTS_JSON)
    )
    swedish = client.get_swedish_instruments()
    # Ska bara returnera Investor B (countryId=1), inte Norsk Hydro (countryId=2)
    assert len(swedish) == 1
    assert swedish[0].ticker == "INVE B"


@respx.mock
def test_raises_on_401(client):
    respx.get(f"{BASE}/instruments").mock(
        return_value=httpx.Response(401, text="Unauthorized")
    )
    with pytest.raises(BorsdataAPIError) as exc_info:
        client.get_instruments()
    assert exc_info.value.status_code == 401


@respx.mock
def test_raises_on_429(client):
    respx.get(f"{BASE}/instruments").mock(
        return_value=httpx.Response(429, text="Too Many Requests")
    )
    with pytest.raises(BorsdataAPIError) as exc_info:
        client.get_instruments()
    assert exc_info.value.status_code == 429


@respx.mock
def test_instrument_with_null_fields(client):
    """Instrument med saknade valfria fält ska parsa utan fel."""
    respx.get(f"{BASE}/instruments").mock(
        return_value=httpx.Response(200, json=INSTRUMENTS_JSON)
    )
    instruments = client.get_instruments()
    hydro = instruments[1]
    assert hydro.isin == "NO0005052605"
    assert hydro.sector_id is None
    assert hydro.branch_id is None
    assert hydro.listing_date is None
