"""Pydantic-modeller som speglar Börsdata API-svaren.

Dokumentation: https://github.com/Borsdata-Sweden/API
"""

from __future__ import annotations

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Referensdata (meta)
# ---------------------------------------------------------------------------


class Country(BaseModel):
    """Land / marknad kopplat till börsen."""

    id: int
    name: str


class Market(BaseModel):
    """Börsplats, t.ex. 'Large Cap' eller 'First North'."""

    id: int
    name: str
    country_id: int = Field(alias="countryId")
    exchange_id: int = Field(alias="exchangeId")

    model_config = {"populate_by_name": True}


class Exchange(BaseModel):
    """Börs-operatör, t.ex. Nasdaq eller NGM."""

    id: int
    name: str
    country_id: int = Field(alias="countryId")

    model_config = {"populate_by_name": True}


class Sector(BaseModel):
    """GICS-sektor."""

    id: int
    name: str


class Branch(BaseModel):
    """GICS-bransch (undernivå till sektor)."""

    id: int
    name: str
    sector_id: int = Field(alias="sectorId")

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Instrument
# ---------------------------------------------------------------------------


class Instrument(BaseModel):
    """Ett listat bolag / instrument på en svensk börs."""

    ins_id: int = Field(alias="insId")
    name: str
    url_name: str = Field(alias="urlName")
    instrument: int  # 1=Aktie, 2=Pref, 3=Certifikat, etc.
    isin: str | None = None
    ticker: str
    yahoo: str | None = None
    sector_id: int | None = Field(default=None, alias="sectorId")
    market_id: int = Field(alias="marketId")
    branch_id: int | None = Field(default=None, alias="branchId")
    country_id: int = Field(alias="countryId")
    listing_date: str | None = Field(default=None, alias="listingDate")
    stock_price_last_updated: str | None = Field(
        default=None, alias="stockPriceLastUpdated"
    )

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# API-svarsomslag
# ---------------------------------------------------------------------------


class CountriesResponse(BaseModel):
    countries: list[Country]


class MarketsResponse(BaseModel):
    markets: list[Market]


class ExchangesResponse(BaseModel):
    exchanges: list[Exchange]


class SectorsResponse(BaseModel):
    sectors: list[Sector]


class BranchesResponse(BaseModel):
    branches: list[Branch]


class InstrumentsResponse(BaseModel):
    instruments: list[Instrument]
