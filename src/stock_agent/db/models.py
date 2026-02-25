"""SQLAlchemy ORM-modeller för aktieanalysagenten.

Tabellerna är normaliserade och speglar Börsdata-strukturen.
Alla tabeller har created_at/updated_at för audit.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Referenstabeller
# ---------------------------------------------------------------------------


class Country(Base):
    """Land kopplat till en börs."""

    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    markets: Mapped[list[Market]] = relationship(back_populates="country")
    exchanges: Mapped[list[Exchange]] = relationship(back_populates="country")
    instruments: Mapped[list[Instrument]] = relationship(back_populates="country")


class Exchange(Base):
    """Börsoperatör (Nasdaq, NGM, Spotlight…)."""

    __tablename__ = "exchanges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_id: Mapped[int] = mapped_column(ForeignKey("countries.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    country: Mapped[Country] = relationship(back_populates="exchanges")
    markets: Mapped[list[Market]] = relationship(back_populates="exchange")


class Market(Base):
    """Marknadssegment (Large Cap, Mid Cap, First North…)."""

    __tablename__ = "markets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_id: Mapped[int] = mapped_column(ForeignKey("countries.id"), nullable=False)
    exchange_id: Mapped[int] = mapped_column(ForeignKey("exchanges.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    country: Mapped[Country] = relationship(back_populates="markets")
    exchange: Mapped[Exchange] = relationship(back_populates="markets")
    instruments: Mapped[list[Instrument]] = relationship(back_populates="market")


class Sector(Base):
    """GICS-sektor."""

    __tablename__ = "sectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    branches: Mapped[list[Branch]] = relationship(back_populates="sector")
    instruments: Mapped[list[Instrument]] = relationship(back_populates="sector")


class Branch(Base):
    """GICS-bransch (undernivå till sektor)."""

    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    sector_id: Mapped[int] = mapped_column(ForeignKey("sectors.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    sector: Mapped[Sector] = relationship(back_populates="branches")
    instruments: Mapped[list[Instrument]] = relationship(back_populates="branch")


# ---------------------------------------------------------------------------
# Instrument (bolag)
# ---------------------------------------------------------------------------


class Instrument(Base):
    """Ett listat bolag eller instrument på en svensk börs.

    ins_id är Börsdata:s primärnyckel och används som PK här för att
    undvika dubbla ID-rader.
    """

    __tablename__ = "instruments"

    ins_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    ticker: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    isin: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    url_name: Mapped[str] = mapped_column(String(300), nullable=False)
    instrument_type: Mapped[int] = mapped_column(Integer, nullable=False)
    yahoo: Mapped[str | None] = mapped_column(String(50), nullable=True)
    listing_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    stock_price_last_updated: Mapped[str | None] = mapped_column(String(40), nullable=True)

    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    country_id: Mapped[int] = mapped_column(ForeignKey("countries.id"), nullable=False)
    sector_id: Mapped[int | None] = mapped_column(
        ForeignKey("sectors.id"), nullable=True
    )
    branch_id: Mapped[int | None] = mapped_column(
        ForeignKey("branches.id"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    market: Mapped[Market] = relationship(back_populates="instruments")
    country: Mapped[Country] = relationship(back_populates="instruments")
    sector: Mapped[Sector | None] = relationship(back_populates="instruments")
    branch: Mapped[Branch | None] = relationship(back_populates="instruments")

    def __repr__(self) -> str:
        return f"<Instrument {self.ticker} ({self.name})>"


# ---------------------------------------------------------------------------
# Ingest-log (spårbarhet)
# ---------------------------------------------------------------------------


class IngestRun(Base):
    """Loggar varje körning av datainsamling."""

    __tablename__ = "ingest_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_type: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "instruments"
    status: Mapped[str] = mapped_column(String(20), nullable=False)   # success / error
    records_upserted: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
