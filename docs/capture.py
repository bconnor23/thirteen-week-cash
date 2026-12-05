"""Capture local HTML documentation previews. No external navigation or uploads."""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--browser", help="Optional installed Chrome/Chromium executable")
args = parser.parse_args()
root = Path(__file__).resolve().parent
with sync_playwright() as p:
    options = {"executable_path": args.browser} if args.browser else {}
    browser = p.chromium.launch(**options)
    page = browser.new_page(viewport={"width": 1600, "height": 1180}, device_scale_factor=1)
    for name in ["Cash Outlook", "Stress Case"]:
        page.goto((root / f"{name}.html").as_uri())
        page.screenshot(path=str(root / f"{name} Dashboard.png"), full_page=True)
    browser.close()
