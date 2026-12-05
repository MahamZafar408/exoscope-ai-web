"""Start the ExoScope AI web app (FastAPI + React) and open it in your browser.

python run_web.py            # http://localhost:8000
PORT=9000 python run_web.py  # other port
"""

from __future__ import annotations

import os
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def main() -> None:
    """Run the server; the browser opens once it has had a moment to start."""
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        print("Frontend not built yet. Run: cd frontend && npm install && npm run build")
    url = f"http://localhost:{port}"
    print(f"\nExoScope AI is starting at {url}  (press Ctrl+C to stop)\n")
    threading.Timer(4.0, lambda: webbrowser.open(url)).start()
    uvicorn.run("api.main:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
