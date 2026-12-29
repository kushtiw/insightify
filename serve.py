"""Run Insightify in production: serves the built frontend and API, and logs plays hourly.

Run a single copy of this process, because the database is one SQLite file.
For development, use app.py and the Vite dev server instead.
"""
import logging
import os
import threading
import time

from waitress import serve

import log_plays
from app import app

LOG_INTERVAL_SECONDS = 60 * 60


def log_plays_forever():
    while True:
        try:
            log_plays.main()
        except Exception:
            logging.exception("Hourly play logging failed; trying again next hour")
        time.sleep(LOG_INTERVAL_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    threading.Thread(target=log_plays_forever, daemon=True).start()
    serve(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
