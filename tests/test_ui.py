"""Prompt 3 UI tests: the five tab routes, the shell parts and the frontend size.

The state-priority rule is checked through node (the JS file exports it for tests); when node is
not installed the test is skipped instead of silently passing. Django-dependent tests follow the
same rule as ``tests.test_web``: they run under ``manage.py test`` and are skipped otherwise.
"""

import os
import shutil
import subprocess
import unittest

try:
    import django  # noqa: F401
    from django.test import SimpleTestCase
    from django.urls import reverse
    HAVE_DJANGO = bool(os.environ.get("DJANGO_SETTINGS_MODULE"))
except ImportError:                                           # pragma: no cover
    HAVE_DJANGO = False
    SimpleTestCase = unittest.TestCase

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STATIC = os.path.join(ROOT, "web", "static", "web")
TEMPLATES = os.path.join(ROOT, "web", "templates", "web")
MAX_FRONTEND_BYTES = 120 * 1024
TABS = ("dashboard", "radio", "hardware", "logs", "system")
TAB_ROUTES = {"dashboard": "index", "radio": "radio", "hardware": "hardware",
              "logs": "logs", "system": "system"}

# The test client uses the host "testserver", which is not in the production ALLOWED_HOSTS.
TEST_HOSTS = ",".join(["testserver"])


def frontend_bytes():
    total = 0
    for folder in (STATIC, TEMPLATES):
        for root, _, names in os.walk(folder):
            for name in names:
                if name.endswith((".css", ".js", ".html")):
                    total += os.path.getsize(os.path.join(root, name))
    return total


class ShellTests(unittest.TestCase):
    def files(self):
        for folder in (STATIC, TEMPLATES):
            for root, _, names in os.walk(folder):
                for name in names:
                    if name.endswith((".css", ".js", ".html")):
                        yield os.path.join(root, name)

    def test_the_five_tabs_are_real_routes(self):
        if not HAVE_DJANGO:
            self.skipTest("needs Django settings")
        for tab in TABS:
            route = TAB_ROUTES[tab]
            self.assertEqual(reverse("web:" + route), "/" if route == "index" else "/" + route + "/", tab)

    def test_tab_links_in_base(self):
        with open(os.path.join(TEMPLATES, "base.html"), encoding="utf-8") as handle:
            text = handle.read()
        # Nav is now rendered from a loop over NAV_ITEMS in views.py, not hardcoded urls.
        self.assertIn("{% for item in nav %}", text)
        self.assertIn("aria-current", text)

    def test_top_bar_has_the_shell_parts(self):
        with open(os.path.join(TEMPLATES, "base.html"), encoding="utf-8") as handle:
            text = handle.read()
        for part in ("mode-pill", "chip-mesh", "chip-zigbee", "heartbeat", "stop-all"):
            self.assertIn(part, text, part)

    def test_frontend_under_120_kb(self):
        size = frontend_bytes()
        self.assertLess(size, MAX_FRONTEND_BYTES, "%d bytes of css+js+html" % size)

    def test_no_inline_style_or_script_in_the_pages(self):
        problems = [os.path.relpath(path, ROOT) for path in self.files()
                    if "<style>" in open(path, encoding="utf-8").read()
                    or "<script>" in open(path, encoding="utf-8").read()]
        self.assertEqual(problems, [])


class StatePriorityTests(unittest.TestCase):
    JS = os.path.join(STATIC, "js", "state_priority.js")

    def test_resolve_state_priority(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = (
            "const {resolveState, STATE_PRIORITY} = require(%r);"
            "const cases = [["
            "{connection_lost: true, level: 3}, 'CONNECTION LOST'],"
            "[{sensor_fault: true, impact: true}, 'SENSOR FAULT'],"
            "[{impact: true, level: 3}, 'IMPACT'],"
            "[{level: 3}, 'DANGER'],[{level: 2}, 'WARNING'],[{level: 1}, 'CAUTION'],"
            "[{no_target: true}, 'NO TARGET'],[{}, 'CLEAR']];"
            "for (const [s, want] of cases) { if (resolveState(s) !== want) {"
            "console.log('FAIL ' + JSON.stringify(s) + ' -> ' + resolveState(s)); process.exit(1); } }"
            "console.log(STATE_PRIORITY.length + ' levels ok');" % self.JS
        )
        result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_dashboard_uses_the_shared_priority_function(self):
        with open(os.path.join(STATIC, "js", "dashboard.js"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("resolveState(", text)


@unittest.skipUnless(HAVE_DJANGO, "needs Django (run with manage.py test)")
class PageRenderTests(SimpleTestCase):
    def setUp(self):
        from django.conf import settings
        saved = list(settings.ALLOWED_HOSTS)
        settings.ALLOWED_HOSTS = saved + ["testserver"]
        self.addCleanup(lambda: setattr(settings, "ALLOWED_HOSTS", saved))

    def test_each_tab_page_renders(self):
        for tab in TABS:
            response = self.client.get(reverse("web:" + TAB_ROUTES[tab]))
            self.assertEqual(response.status_code, 200, tab)
            content = response.content.decode("utf-8")
            self.assertIn('data-nav="%s"' % tab, content, tab)

    def test_demo_endpoints_are_reachable_through_the_client(self):
        response = self.client.get(reverse("api_demo_status"))
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(sorted(body), ["running", "started_at", "steps", "summary"])
        self.assertFalse(body["running"])

    def test_dashboard_js_uses_the_three_demo_endpoints(self):
        with open(os.path.join(STATIC, "js", "dashboard.js"), encoding="utf-8") as handle:
            text = handle.read()
        for path in ("/api/sim/demo/status/", "/api/sim/demo/start/", "/api/sim/demo/stop/"):
            self.assertIn(path, text, path)

    def test_demo_drawer_exists_in_the_dashboard_template(self):
        with open(os.path.join(TEMPLATES, "dashboard.html"), encoding="utf-8") as handle:
            text = handle.read()
        for element in ("demo-start", "demo-stop", "demo-steps", "demo-summary", "demo-state"):
            self.assertIn(element, text, element)


if __name__ == "__main__":
    unittest.main()
