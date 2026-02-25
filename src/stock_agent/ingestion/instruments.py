"""Ingestion av instrument och referensdata från Börsdata till PostgreSQL.

Använder UPSERT (INSERT … ON CONFLICT DO UPDATE) för att vara idempotent –
säker att köra dagligen utan att skapa dubbletter.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stock_agent.api.borsdata import BorsdataClient
from stock_agent.api.borsdata import models as api_models
from stock_agent.db.connection import get_session
from stock_agent.db import models as db_models

log = logging.getLogger(__name__)


class InstrumentIngester:
    """Hämtar och lagrar instrument + referensdata från Börsdata.

    Exempel:
        ingester = InstrumentIngester()
        summary = ingester.run()
        print(summary)
    """

    def __init__(self, client: BorsdataClient | None = None) -> None:
        self._client = client or BorsdataClient()

    # ------------------------------------------------------------------
    # Publik metod
    # ------------------------------------------------------------------

    def run(self, sweden_only: bool = True) -> dict:
        """Kör full ingestion och returnerar en sammanfattning.

        Args:
            sweden_only: Om True hämtas bara svenska instrument (standard).
                         Om False hämtas hela Börsdata-universumet.
        """
        started_at = datetime.now(timezone.utc)
        run_log = db_models.IngestRun(
            run_type="instruments_sweden" if sweden_only else "instruments_global",
            status="running",
            started_at=started_at,
        )

        try:
            log.info("Startar ingestion (sweden_only=%s)", sweden_only)

            counts: dict[str, int] = {}
            counts["countries"] = self._ingest_countries()
            counts["exchanges"] = self._ingest_exchanges()
            counts["markets"] = self._ingest_markets()
            counts["sectors"] = self._ingest_sectors()
            counts["branches"] = self._ingest_branches()

            if sweden_only:
                instruments = self._client.get_swedish_instruments()
            else:
                instruments = self._client.get_instruments()

            counts["instruments"] = self._upsert_instruments(instruments)

            total = sum(counts.values())
            run_log.status = "success"
            run_log.records_upserted = total
            run_log.finished_at = datetime.now(timezone.utc)

            log.info("Ingestion klar. Upsertade: %s", counts)
            return {"status": "success", "counts": counts}

        except Exception as exc:
            run_log.status = "error"
            run_log.error_message = str(exc)[:1000]
            run_log.finished_at = datetime.now(timezone.utc)
            log.exception("Ingestion misslyckades")
            raise
        finally:
            with get_session() as session:
                session.add(run_log)

    # ------------------------------------------------------------------
    # Referensdata-ingestion
    # ------------------------------------------------------------------

    def _ingest_countries(self) -> int:
        countries = self._client.get_countries()
        rows = [{"id": c.id, "name": c.name} for c in countries]
        return self._upsert(db_models.Country, rows, conflict_col="id", update_cols=["name"])

    def _ingest_exchanges(self) -> int:
        exchanges = self._client.get_exchanges()
        rows = [
            {"id": e.id, "name": e.name, "country_id": e.country_id}
            for e in exchanges
        ]
        return self._upsert(
            db_models.Exchange, rows, conflict_col="id", update_cols=["name", "country_id"]
        )

    def _ingest_markets(self) -> int:
        markets = self._client.get_markets()
        rows = [
            {
                "id": m.id,
                "name": m.name,
                "country_id": m.country_id,
                "exchange_id": m.exchange_id,
            }
            for m in markets
        ]
        return self._upsert(
            db_models.Market,
            rows,
            conflict_col="id",
            update_cols=["name", "country_id", "exchange_id"],
        )

    def _ingest_sectors(self) -> int:
        sectors = self._client.get_sectors()
        rows = [{"id": s.id, "name": s.name} for s in sectors]
        return self._upsert(db_models.Sector, rows, conflict_col="id", update_cols=["name"])

    def _ingest_branches(self) -> int:
        branches = self._client.get_branches()
        rows = [
            {"id": b.id, "name": b.name, "sector_id": b.sector_id}
            for b in branches
        ]
        return self._upsert(
            db_models.Branch, rows, conflict_col="id", update_cols=["name", "sector_id"]
        )

    # ------------------------------------------------------------------
    # Instrument-upsert
    # ------------------------------------------------------------------

    def _upsert_instruments(self, instruments: list[api_models.Instrument]) -> int:
        rows = [
            {
                "ins_id": i.ins_id,
                "name": i.name,
                "ticker": i.ticker,
                "isin": i.isin,
                "url_name": i.url_name,
                "instrument_type": i.instrument,
                "yahoo": i.yahoo,
                "listing_date": i.listing_date,
                "stock_price_last_updated": i.stock_price_last_updated,
                "market_id": i.market_id,
                "country_id": i.country_id,
                "sector_id": i.sector_id,
                "branch_id": i.branch_id,
            }
            for i in instruments
        ]
        return self._upsert(
            db_models.Instrument,
            rows,
            conflict_col="ins_id",
            update_cols=[
                "name",
                "ticker",
                "isin",
                "url_name",
                "instrument_type",
                "yahoo",
                "listing_date",
                "stock_price_last_updated",
                "market_id",
                "sector_id",
                "branch_id",
            ],
        )

    # ------------------------------------------------------------------
    # Generisk UPSERT-hjälpare
    # ------------------------------------------------------------------

    @staticmethod
    def _upsert(
        model: type,
        rows: list[dict],
        conflict_col: str,
        update_cols: list[str],
    ) -> int:
        """PostgreSQL UPSERT via ON CONFLICT DO UPDATE.

        Sätter updated_at automatiskt vid uppdatering.
        Returnerar antalet berörda rader.
        """
        if not rows:
            return 0

        now = datetime.now(timezone.utc)
        for row in rows:
            row.setdefault("created_at", now)
            row["updated_at"] = now

        stmt = pg_insert(model).values(rows)
        update_dict = {col: stmt.excluded[col] for col in update_cols}
        update_dict["updated_at"] = now

        stmt = stmt.on_conflict_do_update(
            index_elements=[conflict_col],
            set_=update_dict,
        )

        with get_session() as session:
            result = session.execute(stmt)
            return result.rowcount
