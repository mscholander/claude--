#!/usr/bin/env python3
"""Hämtar alla bolag listade på svenska börser och sparar i PostgreSQL.

Kör manuellt eller via cron/scheduler:
    python scripts/fetch_instruments.py

Flaggor:
    --global    Hämta hela Börsdata-universumet (ej bara Sverige)
    --dry-run   Visa data utan att skriva till databasen
"""

import argparse
import logging
import sys
from pathlib import Path

# Se till att src/ finns i sökvägen
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from rich.console import Console
from rich.table import Table

from stock_agent.api.borsdata import BorsdataClient
from stock_agent.ingestion import InstrumentIngester

console = Console()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Hämta instrument från Börsdata")
    parser.add_argument(
        "--global",
        dest="global_mode",
        action="store_true",
        help="Hämta hela Börsdata-universumet, inte bara Sverige",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Visa resultat utan att skriva till databasen",
    )
    return parser.parse_args()


def dry_run(global_mode: bool) -> None:
    """Hämta och visa utan att spara."""
    with BorsdataClient() as client:
        if global_mode:
            instruments = client.get_instruments()
        else:
            instruments = client.get_swedish_instruments()

    markets_seen: dict[int, int] = {}
    for i in instruments:
        markets_seen[i.market_id] = markets_seen.get(i.market_id, 0) + 1

    table = Table(title=f"Instrument ({len(instruments)} st)")
    table.add_column("ins_id", style="dim")
    table.add_column("Ticker", style="bold cyan")
    table.add_column("Namn")
    table.add_column("ISIN")
    table.add_column("Market ID")

    for inst in instruments[:50]:
        table.add_row(
            str(inst.ins_id),
            inst.ticker,
            inst.name[:40],
            inst.isin or "–",
            str(inst.market_id),
        )

    console.print(table)
    if len(instruments) > 50:
        console.print(f"[dim]… och {len(instruments) - 50} till[/dim]")

    console.print("\n[bold]Fördelning per marknad:[/bold]")
    for market_id, count in sorted(markets_seen.items()):
        console.print(f"  Market {market_id}: {count} instrument")


def main() -> None:
    args = parse_args()

    if args.dry_run:
        console.print("[yellow]DRY RUN – ingenting sparas i databasen[/yellow]")
        dry_run(args.global_mode)
        return

    ingester = InstrumentIngester()
    summary = ingester.run(sweden_only=not args.global_mode)

    table = Table(title="Ingestion klar")
    table.add_column("Tabell")
    table.add_column("Upsertade rader", justify="right")
    for table_name, count in summary["counts"].items():
        table.add_row(table_name, str(count))

    console.print(table)
    console.print(f"\n[green]Status: {summary['status']}[/green]")


if __name__ == "__main__":
    main()
