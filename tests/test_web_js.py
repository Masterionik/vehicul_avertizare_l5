"""Run the JavaScript unit tests (tests/test_ui_state.js) with node --test.

Skipped when node is not installed.
"""
import os
import shutil
import subprocess
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
JS_TEST = os.path.join(ROOT, "tests", "test_ui_state.js")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class WebJsTests(unittest.TestCase):
    def test_ui_state_js(self):
        result = subprocess.run(
            ["node", "--test", JS_TEST],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=ROOT
        )
        self.assertEqual(result.returncode, 0, f"node --test failed:\n{result.stdout}\n{result.stderr}")


if __name__ == "__main__":
    unittest.main()
