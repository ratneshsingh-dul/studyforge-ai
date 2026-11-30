"""Rehearse the local demo in Edge. Requires Playwright and a running local server."""
from playwright.sync_api import sync_playwright, expect
from pathlib import Path
from argparse import ArgumentParser

parser = ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8714")
parser.add_argument("--screenshot", type=Path)
args = parser.parse_args()
with sync_playwright() as runner:
    browser = runner.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width":1320,"height":900})
    page.goto(args.url)
    page.get_by_role("button",name="Explore the sample notebook").click()
    expect(page.locator("#title")).to_have_text("Retrieval field notes.pdf")
    page.get_by_role("button",name="Find evidence").click()
    citation = page.locator("summary").filter(has_text="p. 2")
    citation.click()
    expect(page.get_by_role("link",name="Open original PDF at page 2")).to_be_visible()
    if args.screenshot:
        page.screenshot(path=str(args.screenshot),full_page=True)
    page.reload()
    expect(page.locator("#log")).to_contain_text("Recall measures")
    page.get_by_role("button",name="Revision & practice").click()
    page.get_by_label("Missing word").fill("wrong")
    page.get_by_role("button",name="Check answer").click()
    expect(page.locator("#score")).to_contain_text("1 attempts")
    print("Passed guest sample, page 2 citation, persisted chat, and scored quiz in Edge.")
    browser.close()
