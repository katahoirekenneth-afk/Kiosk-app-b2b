"""Write api/openapi.json from the app, or with --check fail if the committed copy is out of date (CI)."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api.app import app  # noqa: E402

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "openapi.json")
text = json.dumps(app.openapi(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
if "--check" in sys.argv:
    if old != text:
        print("api/openapi.json is out of date: run python3 api/export_openapi.py")
        sys.exit(1)
    print("api/openapi.json is up to date")
elif old != text:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("Wrote api/openapi.json")
