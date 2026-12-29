"""Public page regressions for Driver and Engineering modes."""
from django.test import SimpleTestCase, override_settings


@override_settings(ALLOWED_HOSTS=["testserver"])
class WorkbenchTests(SimpleTestCase):
    def test_driver_is_read_only(self):
        self.assertContains(self.client.get("/"), 'id="banner-word"')
        for action in ('id="demo-start"', 'id="stop-all"', 'id="mode-hw"', 'id="last-log"'):
            self.assertNotContains(self.client.get("/"), action)

    def test_workbench(self):
        pages = ("overview", "radio", "hardware", "simulation", "logs", "tests", "system")
        for page in pages:
            response = self.client.get("/" + page + "/")
            self.assertContains(response, 'aria-current="page"', count=1)
            for key in pages:
                self.assertContains(response, 'data-nav="%s"' % key, count=1)

    def test_legacy_links(self):
        for sub, control in (("sim-inputs", "demo-start"), ("test-report", "run-all")):
            self.assertContains(self.client.get("/hardware/?sub=" + sub), 'id="%s"' % control, count=1)
