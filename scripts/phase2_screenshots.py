"""Firefox Marionette viewport captures against an isolated SIMULATED Django worker."""
import base64
import io
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import urlopen
from zipfile import ZipFile
from wsgiref.simple_server import make_server, WSGIRequestHandler

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/screenshots/phase2_5"
sys.path.insert(0, str(ROOT))
os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", DJANGO_DEBUG="1", NODE_AUTOSTART="0",
                  MCD_SIMULATE="1", MCD_GPIO_ENABLED="0", MCD_HW_TESTS="0", MCD_RADIO_SIMULATE="1", AVS_IMPACT_MIN_EDGES="3")
for key in ("SIM_V2_PORT", "SIM_V2_HOST", "SIM_V3_PORT", "SIM_V3_HOST"):
    os.environ.pop(key, None)

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.wsgi import get_wsgi_application

app = StaticFilesHandler(get_wsgi_application())
from app import node
from web import api

offline = threading.Event()
posts = []


def serve(env, start):
    if offline.is_set() and env["PATH_INFO"].startswith("/api/"):
        start("503 Unavailable", [("Content-Type", "application/json")])
        return [b"{}"]
    def record(status, headers, exc_info=None):
        if env["REQUEST_METHOD"] == "POST":
            posts.append((env["PATH_INFO"], int(status[:3])))
            print(posts[-1], flush=True)
        return start(status, headers, exc_info)
    return app(env, record)


class Quiet(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        pass


def exercise(sock, origin):
    stream = sock.makefile("rb")

    def read():
        size = b""
        while (c := stream.read(1)) != b":":
            if not c:
                raise EOFError
            size += c
        return json.loads(stream.read(int(size)))

    read()

    def call(method, **params):
        msg = json.dumps([0, 1, "WebDriver:" + method, params]).encode()
        sock.sendall(str(len(msg)).encode() + b":" + msg)
        _, _, err, data = read()
        if err:
            raise RuntimeError(err["message"])
        return data

    def js(script):
        return call("ExecuteScript", script=script, args=[], newSandbox=True)["value"]

    def wait(expr, seconds=6):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if js("return " + expr):
                return
            time.sleep(.08)
        raise RuntimeError(expr, js("return document.body.innerText.slice(0,600)"))

    mobile = None

    def size(w, h):
        nonlocal mobile
        if mobile:
            call("SwitchToFrame", id=None)
            js("document.querySelector('iframe').remove()")
            mobile = None
        if w == 390:
            size(800, 900)
            # Firefox enforces a minimum outer width. Capture the actual child viewport.
            frame = js("""
                const f = document.createElement('iframe');
                f.style.cssText = 'position:fixed;inset:0;border:0;width:390px;height:844px;z-index:99';
                f.src = window.location.href;
                document.body.append(f);
                return f;
            """)
            mobile = next(iter(frame.values()))
            time.sleep(.65)
            call("SwitchToFrame", id=0)
            wait("document.getElementById('heartbeat')?.textContent === 'Running'")
            assert js("return [window.innerWidth,window.innerHeight]") == [w,h]
            return w,h
        call("SetWindowRect", width=w, height=h)
        dw, dh = js("return [window.outerWidth-window.innerWidth,window.outerHeight-window.innerHeight]")
        call("SetWindowRect", width=w+dw, height=h+dh)
        time.sleep(.2)
        actual = js("return [window.innerWidth,window.innerHeight]")
        if actual != [w, h]:
            raise RuntimeError(actual)
        return w, h

    def visit(path):
        call("Navigate", url=origin + path)
        wait("document.getElementById('heartbeat').textContent !== 'Connecting…'")
        time.sleep(.4)

    def click(selector):
        wait(f'document.querySelector("{selector}")?.matches(":enabled")')
        js(f'document.querySelector("{selector}").click()')

    def check(view, name=None):
        dims = js("return [document.documentElement.scrollWidth,document.documentElement.scrollHeight]")
        print(name or js("return window.location.pathname"), view, dims, flush=True)
        assert dims[0] <= view[0]
        if js("return window.location.pathname === '/'"):
            assert dims[1] <= view[1]
        if name:
            if mobile:
                call("SwitchToFrame", id=None)
                shot = call("TakeScreenshot", id=mobile, full=False)
                call("SwitchToFrame", id=0)
            else:
                shot = call("TakeScreenshot", full=False)
            data = base64.b64decode(shot["value"])
            assert struct.unpack(">II", data[16:24]) == view
            (OUT / f"{name}-{view[0]}x{view[1]}.png").write_bytes(data)

    def driver(word, name=None):
        wait(f'document.getElementById("banner-word").textContent === "{word}"')
        check(pi, "driver-" + name if name else None)

    print(call("NewSession", capabilities={"alwaysMatch": {}})["capabilities"]["browserVersion"])
    pi = size(800, 480)
    offline.set()
    visit("/")
    driver("CONNECTION LOST")
    offline.clear()
    wait("document.getElementById('heartbeat').textContent==='Running'")
    driver("CLEAR", "clear")
    for cm, level in [(120, "CAUTION"), (80, "WARNING"), (30, "DANGER")]:
        assert api.sim_distance(cm)[0] == 200
        driver(level, level.lower())
    check(size(390, 844), "driver-mobile")
    check(size(1920, 1080))
    size(*pi)
    assert api.sim_vibration(6)[0] == 200
    driver("IMPACT", "impact")
    assert api.sim_distance(0)[0] == 200
    driver("NO TARGET", "no-data")
    assert api.sim_distance(300)[0] == 200
    driver("CLEAR")
    start = time.monotonic()
    offline.set()
    driver("CONNECTION LOST")
    print("Loss detection", time.monotonic() - start)
    assert time.monotonic() - start < 3
    offline.clear()
    driver("CLEAR", "recovered")
    node.NODE_vStop()
    driver("RUNTIME STOPPED")
    node.NODE_vStart()
    driver("CLEAR")
    visit("/simulation/")
    click("#demo-start")
    wait("document.getElementById('demo-state').textContent==='running'")
    click("#demo-stop")
    wait("document.getElementById('demo-state').textContent==='idle'")
    assert posts[-2:] == [("/api/sim/demo/start/", 202), ("/api/sim/demo/stop/", 200)]
    click("#demo-start")
    wait("document.getElementById('demo-summary').textContent.includes('5/5')", 20)
    print("Demo stop and all five steps verified")
    # Both virtual sources must be accepted before repeating the demo in place.
    worker = node.NODE_tRuntime()
    click("#alert-send")
    wait("document.getElementById('scenario').textContent.includes('Remote L3')")
    js("document.getElementById('vehicle').value='V3'; document.getElementById('alert-level').value='warning'")
    click("#alert-send")
    wait("document.getElementById('scenario').textContent.includes('Remote L2')")
    assert {"V2","V3"} <= {a["name"] for a in api.state()["remote_alerts"]}
    click("#scenario-reset")
    wait("document.getElementById('sim-result').textContent.includes('reset')")
    wait("document.getElementById('scenario').textContent.includes('Remote L0')")
    assert api.state()["distance_cm"] == 300 and not api.state()["last_remote_alert"]
    assert node.NODE_tRuntime() is worker
    visit("/tests/")
    click("[data-test='demo']")
    time.sleep(2.5)
    wait("document.getElementById('test-rows').textContent.includes('RUNNING')")
    wait("document.getElementById('test-rows').textContent.includes('5/5')", 18)
    pages = {"hardware":"hardware-lab", "radio":"radio-lab", "simulation":"simulation",
             "tests":"validation", "logs":"diagnostics", "system":"settings",
             "overview":"engineering-overview", "devices":None}
    for path, name in pages.items():
        view = size(1280, 800)
        visit("/" + path + "/")
        if path == "hardware":
            click("#read")
            wait("document.getElementById('read-result').textContent.includes('cm')")
            click("[data-output='led']")
            wait("document.getElementById('bench-result').textContent.includes('requested')")
            click("#stop-all")
            click("#confirm-yes")
            assert js("return document.querySelector('[data-test=ultrasonic_burst]').disabled")
            click("#run-all")
            wait("document.getElementById('test-rows').textContent.includes('PASS')")
            time.sleep(3.6)
        elif path == "radio":
            click("#mesh-test")
            wait("document.getElementById('send-result').textContent.includes('bytes')")
            click("#loop")
            wait("document.getElementById('reply').textContent.includes('SIMULATED')")
            wait("document.querySelector('#packets tr.row-click') != null")
            js("document.querySelector('#packets tr.row-click').click()")
            wait("document.getElementById('packet-detail-body').textContent.includes('raw_hex')")
            click("#packet-close")
        elif path == "simulation":
            js("document.getElementById('dist-value').value = '60'")
            click("#dist-set")
            wait("document.getElementById('scenario').textContent.includes('WARNING')")
            click("[data-cm='300']")
            wait("document.getElementById('scenario').textContent.includes('CLEAR')")
            check(view,name)
            name = None
            click("#alert-send")
            wait("document.getElementById('sim-result').textContent.includes('queued')")
            wait("document.getElementById('scenario').textContent.includes('Remote L3')")
            assert js("return document.getElementById('demo-start').disabled")
        elif path == "tests":
            click("[data-test='rte']")
            wait("document.getElementById('test-rows').textContent.includes('PASS')")
        elif path == "logs":
            click("#pause")
            click("#resume")
        elif path == "system":
            click("#to-hw")
            click("#confirm-no")
        check(view, name)
        for dims in [(390, 844), (800, 480), (1920, 1080)]:
            check(size(*dims))
    assert all(200 <= status < 300 for _, status in posts)
    assert sum(path == "/api/tests/run/" for path, _ in posts) == 4
    assert posts.count(("/api/sim/reset/", 200)) == 1
    with urlopen(origin + "/api/export/bundle.zip/", timeout=10) as response:
        with ZipFile(io.BytesIO(response.read())) as archive:
            assert archive.testzip() is None
            print("Evidence export", archive.namelist())
    call("DeleteSession")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    host = "127.0.0.1"
    with tempfile.TemporaryDirectory() as profile, make_server(host, 0, serve, handler_class=Quiet) as server:
        with socket.socket() as reserve:
            reserve.bind((host, 0))
            port = reserve.getsockname()[1]
        Path(profile, "user.js").write_text(f'user_pref("marionette.port", {port});\n')
        node.NODE_vStart()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        firefox = subprocess.Popen(["firefox", "--headless", "--no-remote", "--profile", profile,
                                    "--marionette", "about:blank"], stdout=subprocess.DEVNULL)
        try:
            for _ in range(80):
                try:
                    connection = socket.create_connection((host, port), timeout=15)
                    break
                except OSError:
                    time.sleep(.25)
            else:
                raise RuntimeError("Firefox unavailable")
            with connection:
                exercise(connection, f"http://{host}:{server.server_port}")
        finally:
            firefox.terminate()
            firefox.wait(timeout=10)
            server.shutdown()
            node.NODE_vStop()
