"""Indicator dashboard server: reads CommCare form submissions on the server and serves summaries.

Offline (fictional fixtures):  DASHBOARD_OFFLINE=true python server.py
Live:                           fill in .env, then python server.py (or gunicorn, see deploy/)

The browser never sees the CommCare key. Results are cached for CACHE_SECONDS; add
?refresh=1 to /api/dashboard-data to fetch again.
"""

import json
import logging
import os
import time
from datetime import date
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from dashsrv.calendar import parse_date
from dashsrv.source import CommCareSource, FixtureSource
from dashsrv.transform import summarise

ROOT = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

OFFLINE = os.getenv("DASHBOARD_OFFLINE", "false").lower() in {"1", "true", "yes"}
CACHE_SECONDS = int(os.getenv("CACHE_SECONDS", "300"))
PROJECT_START = parse_date(os.getenv("PROJECT_START", "2026-01-05"))
TODAY = parse_date(os.getenv("DASHBOARD_TODAY", "")) if os.getenv("DASHBOARD_TODAY") else None

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = Flask(__name__, static_folder=None)
INDICATORS = json.loads((ROOT / "config" / "indicators.json").read_text(encoding="utf-8"))
TARGETS = json.loads((ROOT / "config" / "targets.json").read_text(encoding="utf-8"))
_cache = {"ts": 0.0, "data": None}


def source():
    if OFFLINE:
        return FixtureSource(ROOT / "fixtures")
    needed = {k: os.getenv(k, "") for k in ["COMMCARE_DOMAIN", "COMMCARE_USERNAME", "COMMCARE_API_KEY", "COMMCARE_XMLNS"]}
    missing = [k for k, v in needed.items() if not v or v.startswith(("your-", "paste-"))]
    if missing:
        raise RuntimeError("Not configured: " + ", ".join(missing))
    return CommCareSource(os.getenv("COMMCARE_BASE_HOST", "https://www.commcarehq.org"), needed["COMMCARE_DOMAIN"],
                          needed["COMMCARE_USERNAME"], needed["COMMCARE_API_KEY"], needed["COMMCARE_XMLNS"],
                          int(os.getenv("MAX_FORMS", "5000")))


def build(start=None, end=None):
    forms = source().forms(start, end)
    return summarise(forms, INDICATORS, TARGETS, PROJECT_START, TODAY or date.today())


@app.route("/")
def index():
    return send_from_directory(ROOT / "static", "index.html")


@app.route("/api/health")
def health():
    # Deliberately says nothing about the project space or account.
    return jsonify({"ok": True, "mode": "offline" if OFFLINE else "live", "cache_seconds": CACHE_SECONDS,
                    "cached_age_seconds": round(time.time() - _cache["ts"]) if _cache["data"] else None})


@app.route("/api/indicators")
def indicators():
    return jsonify({"indicators": INDICATORS, "targets": TARGETS})


@app.route("/api/dashboard-data")
def dashboard_data():
    start, end = request.args.get("start"), request.args.get("end")
    for value in (start, end):
        if value and not parse_date(value):
            return jsonify({"error": "Dates must be YYYY-MM-DD"}), 400
    use_cache = not start and not end and request.args.get("refresh") != "1"
    try:
        if use_cache and _cache["data"] and time.time() - _cache["ts"] < CACHE_SECONDS:
            return jsonify({**_cache["data"], "cached": True})
        data = build(start, end)
        if not start and not end:
            _cache.update(ts=time.time(), data=data)
        return jsonify({**data, "cached": False})
    except Exception as exc:  # report the failure without exposing details of the request
        logging.exception("Dashboard refresh failed")
        if _cache["data"]:
            return jsonify({**_cache["data"], "cached": True, "warning": "Showing the last good data: " + str(exc)[:120]})
        return jsonify({"error": "Data could not be loaded. Check the server log."}), 502


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8080")))
