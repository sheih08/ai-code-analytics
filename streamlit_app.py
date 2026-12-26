"""Launch the original app.py with the bundled anonymized UC4 dataset."""

import os
from pathlib import Path
import runpy


if __name__ == "__main__":
    snapshot = Path(__file__).resolve().parent / "public_demo"
    os.environ.update(
        UC4_DB_PATH=str(snapshot / "demo.sqlite"),
        UC4_DATASET_ID=(snapshot / "version.txt").read_text(encoding="ascii").strip(),
        UC4_DEMO="0",  # Use the SQLite reporting service, not the single-release JSON example.
    )
    runpy.run_module("app", run_name="__main__")
