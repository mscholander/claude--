#!/usr/bin/env python3
"""Initierar databasen – kör Alembic-migreringar.

    python scripts/init_db.py
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))


def main() -> None:
    print("Kör Alembic-migreringar…")
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 0:
        print("Migrering misslyckades!", file=sys.stderr)
        sys.exit(1)
    print("Databas initierad.")


if __name__ == "__main__":
    main()
