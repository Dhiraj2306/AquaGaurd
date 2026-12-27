"""Hydronex launcher script.

Initializes and seeds the SQLite database if needed, then starts the
Streamlit web application.

Usage:
    python run.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.seed import ensure_seeded  # noqa: E402


def main() -> int:
    """Ensure database readiness and launch Streamlit."""
    print("Hydronex - Initializing database...")
    stats = ensure_seeded()
    if stats.get("seeded"):
        print(
            "Seeded initial network: "
            f"{stats['roads']} roads, "
            f"{stats['buildings']} buildings, "
            f"{stats['sensors']} sensors, "
            f"{stats['batches']} historical batches."
        )
    else:
        print(
            "Database ready: "
            f"{stats['roads']} roads, "
            f"{stats['buildings']} buildings, "
            f"{stats['sensors']} sensors."
        )

    app_path = ROOT_DIR / "frontend" / "app.py"
    cmd = [sys.executable, "-m", "streamlit", "run", str(app_path)]
    print(f"Launching Hydronex UI: {' '.join(cmd)}")
    try:
        return subprocess.call(cmd, cwd=str(ROOT_DIR))
    except KeyboardInterrupt:
        print("\nHydronex stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

