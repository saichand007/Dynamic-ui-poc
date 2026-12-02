"""Write the list of widget types for the frontend contract test.

Run after changing the catalog:  python scripts/export_widget_types.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.catalog import WIDGET_MODELS  # noqa: E402

out = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "generated" / "widget-types.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(sorted(WIDGET_MODELS), indent=2) + "\n")
print(f"wrote {out}")
