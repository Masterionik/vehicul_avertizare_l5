#!/usr/bin/env python3
"""Take screenshots of the AVS UI at 800x480 and 390x844 in three states (clear, danger, offline).

Usage: .venv/bin/python scripts/ui_screenshots.py
Requires: Playwright with Chromium installed.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["MCD_SIMULATE"] = "1"
os.environ["DJANGO_DEBUG"] = "1"

import django
django.setup()

from django.test.utils import setup_test_environment
from django.test.runner import DiscoverRunner

setup_test_environment()
runner = DiscoverRunner(verbosity=0)
old_config = runner.setup_databases()

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.servers.basehttp import WSGIServer
from django.core.wsgi import get_wsgi_application

# Start a test server in a thread
import threading
from wsgiref.simple_server import make_server, WSGIRequestHandler

class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass

app = StaticFilesHandler(get_wsgi_application())
server = make_server("127.0.0.1", 8765, app, handler_class=QuietHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
time.sleep(0.5)

from playwright.sync_api import sync_playwright

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(exist_ok=True)

def take_screenshots(page, prefix):
    """Take screenshots at 800x480 and 390x844."""
    for w, h in [(800, 480), (390, 844)]:
        page.set_viewport_size({"width": w, "height": h})
        time.sleep(0.3)
        page.screenshot(path=str(OUT / f"{prefix}_{w}x{h}.png"), full_page=False)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context()
    page = ctx.new_page()

    # State 1: clear (default simulation state)
    page.goto("http://127.0.0.1:8765/")
    time.sleep(1.5)  # let poll run a few times
    take_screenshots(page, "dashboard_clear")

    # State 2: danger (set distance to 20 cm via simulation API)
    page.evaluate("""
        fetch('/api/sim/distance/', {
            method: 'POST',
            headers: {'Content-Type': 'application/json', 'X-CSRFToken': document.querySelector('meta[name=csrf-token]').content},
            body: JSON.stringify({distance_cm: 20})
        })
    """)
    time.sleep(1.5)
    take_screenshots(page, "dashboard_danger")

    # State 3: offline (stop the server) — acceptance: within 3 s the page shows NO DATA
    server.shutdown()
    server.server_close()
    time.sleep(0.3)
    page.wait_for_timeout(2800)  # poll fails, 2 s stale threshold, banner must be up by 3 s
    take_screenshots(page, "dashboard_offline")

    # State 4: recovery (restart the server) — acceptance: the page recovers by itself
    server = make_server("127.0.0.1", 8765, app, handler_class=QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.5)  # let the server bind
    page.wait_for_timeout(4500)  # back-off poll (up to 4 s) + "Reconnected" for 3 s
    take_screenshots(page, "dashboard_recovered")

    browser.close()

runner.teardown_databases(old_config)
print(f"Screenshots saved to {OUT}")
