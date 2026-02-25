"""Klient mot Börsdata REST API v1.

Börsdata kräver en API-nyckel som skickas som query-parameter `authKey`.
Alla anrop sker med HTTPS och returnerar JSON.

Referens: https://github.com/Borsdata-Sweden/API/wiki
"""

from __future__ import annotations

import logging
from typing import TypeVar

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from stock_agent.config import settings
from .models import (
    Branch,
    BranchesResponse,
    CountriesResponse,
    Country,
    Exchange,
    ExchangesResponse,
    Instrument,
    InstrumentsResponse,
    Market,
    MarketsResponse,
    Sector,
    SectorsResponse,
)

log = logging.getLogger(__name__)

# Svenska länder-ID:n i Börsdata
SWEDEN_COUNTRY_ID = 1

T = TypeVar("T")


class BorsdataAPIError(Exception):
    """Fel som kommer från Börsdata API."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}: {message}")


class BorsdataClient:
    """Synkron HTTP-klient mot Börsdata API v1.

    Exempel:
        with BorsdataClient() as client:
            instruments = client.get_instruments()

    Klienten hanterar:
    - Automatisk API-nyckel i varje anrop
    - Retry med exponentiell back-off vid nätverksfel
    - Tydliga undantag vid API-fel
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._api_key = api_key or settings.borsdata_api_key
        self._base_url = (base_url or settings.borsdata_base_url).rstrip("/")
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=timeout,
            headers={"Accept": "application/json"},
        )

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "BorsdataClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ------------------------------------------------------------------
    # Intern hjälpmetod
    # ------------------------------------------------------------------

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(4),
        before_sleep=before_sleep_log(log, logging.WARNING),
        reraise=True,
    )
    def _get(self, path: str, **extra_params: str) -> dict:
        """Gör ett GET-anrop och returnerar JSON-kroppen som dict."""
        params = {"authKey": self._api_key, **extra_params}
        log.debug("GET %s params=%s", path, {k: v for k, v in params.items() if k != "authKey"})

        response = self._client.get(path, params=params)

        if response.status_code != 200:
            raise BorsdataAPIError(response.status_code, response.text[:300])

        return response.json()

    # ------------------------------------------------------------------
    # Referensdata-endpoints
    # ------------------------------------------------------------------

    def get_countries(self) -> list[Country]:
        """Hämta alla länder som finns i Börsdata."""
        data = self._get("/countries")
        return CountriesResponse.model_validate(data).countries

    def get_markets(self) -> list[Market]:
        """Hämta alla marknader (Large Cap, Mid Cap, First North…)."""
        data = self._get("/markets")
        return MarketsResponse.model_validate(data).markets

    def get_exchanges(self) -> list[Exchange]:
        """Hämta alla börser (Nasdaq, NGM, Spotlight…)."""
        data = self._get("/exchanges")
        return ExchangesResponse.model_validate(data).exchanges

    def get_sectors(self) -> list[Sector]:
        """Hämta alla GICS-sektorer."""
        data = self._get("/sectors")
        return SectorsResponse.model_validate(data).sectors

    def get_branches(self) -> list[Branch]:
        """Hämta alla GICS-branscher."""
        data = self._get("/branches")
        return BranchesResponse.model_validate(data).branches

    # ------------------------------------------------------------------
    # Instrument-endpoints
    # ------------------------------------------------------------------

    def get_instruments(self) -> list[Instrument]:
        """Hämta alla instrument i hela Börsdata-universumet."""
        data = self._get("/instruments")
        return InstrumentsResponse.model_validate(data).instruments

    def get_swedish_instruments(self) -> list[Instrument]:
        """Hämta alla instrument listade på svenska börser.

        Filtrerar på country_id == SWEDEN_COUNTRY_ID (1).
        Returnerar aktier, preffar och övriga instrumenttyper.
        """
        all_instruments = self.get_instruments()
        swedish = [i for i in all_instruments if i.country_id == SWEDEN_COUNTRY_ID]
        log.info(
            "Hämtade %d svenska instrument (totalt %d i API:et)",
            len(swedish),
            len(all_instruments),
        )
        return swedish

    def get_global_instruments(self) -> list[Instrument]:
        """Hämta instrument från alla länder (global endpoint)."""
        data = self._get("/instruments/global")
        return InstrumentsResponse.model_validate(data).instruments
