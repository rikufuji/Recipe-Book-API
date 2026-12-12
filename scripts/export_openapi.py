"""Regenerate docs/openapi.json from the app definition.

Run from the project root after changing any route or schema:

    python scripts/export_openapi.py

A test fails if the committed file drifts from the code, so this keeps the
written contract honest.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402  (needs the path tweak above)

target = ROOT / "docs" / "openapi.json"
target.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
print(f"Wrote {target.relative_to(ROOT)}")
