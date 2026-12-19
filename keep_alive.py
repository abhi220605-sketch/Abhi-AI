"""Tiny web server: Render needs an open port, UptimeRobot pings /health."""
import os
import threading

from flask import Flask

app = Flask(__name__)


@app.route("/")
def home():
    return "AI bot is running ✅", 200


@app.route("/health")
def health():
    return "OK", 200


def _run():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, use_reloader=False)


def keep_alive():
    threading.Thread(target=_run, daemon=True).start()
