"""Take the Prompt 3 acceptance screenshots: five tabs at three sizes (playwright, headless)."""

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8330"
PAGES = [("", "dashboard"), ("radio/", "radio"), ("hardware/", "hardware"),
         ("logs/", "logs"), ("system/", "system")]
SIZES = [(800, 480), (390, 844), (1280, 800)]

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width, height in SIZES:
        page = browser.new_page(viewport={"width": width, "height": height})
        for path, name in PAGES:
            page.goto(BASE + "/" + path, wait_until="networkidle")
            page.wait_for_timeout(4000)          # let the 500 ms poll paint live values + history
            out = "docs/screenshots/%d%d_%s.png" % (width, height, name)
            page.screenshot(path=out, full_page=True)
            print(out, len(page.content()))
        page.close()
    browser.close()
