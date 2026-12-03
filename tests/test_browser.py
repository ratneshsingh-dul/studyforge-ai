"""Headless Brave smoke tests against an isolated local StudyForge server."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
BRAVE = Path(r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")

@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    if not BRAVE.is_file():
        pytest.skip("Brave is not installed")
    temp = tmp_path_factory.mktemp("browser")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = os.environ.copy()
    env.update(DATABASE_URL=f"sqlite:///{(temp / 'test.db').as_posix()}",
               UPLOAD_DIR=str(temp / "uploads"), GEMINI_API_KEY="",
               JWT_SECRET="browser-test-secret-only")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app",
                                "--host", "127.0.0.1", "--port", str(port)],
                               cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        if process.poll() is not None:
            pytest.fail("Browser test server stopped during startup")
        try:
            with urlopen(url + "/ready", timeout=.5) as response:
                if response.status == 200:
                    break
        except OSError:
            time.sleep(.1)
    else:
        process.terminate()
        pytest.fail("Browser test server did not become ready")
    yield url
    process.terminate()
    process.wait(timeout=10)

@pytest.fixture
def page(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(BRAVE), headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.add_init_script("sessionStorage.setItem('studyforge-intro-seen','1')")
        page.goto(live_server)
        yield page
        browser.close()

def test_frontend_register_sample_question_and_sign_out(page):
    page.locator("#email").fill("browser@example.org")
    page.locator("#password").fill("safe-password-123")
    page.get_by_role("button", name="Create account").click()
    expect(page.locator("#identity")).to_have_text("browser@example.org")
    page.locator("#sample").click()
    expect(page.locator("#title")).to_have_text("Retrieval field notes.pdf")
    page.locator("#question").fill("What does recall measure?")
    expect(page.locator("#question-count")).to_have_text("25 / 500")
    page.get_by_role("button", name="Find in my notes").click()
    expect(page.locator("#log")).to_contain_text("Closest passage")
    expect(page.locator("#question-count")).to_have_text("0 / 500")
    page.get_by_role("button", name="Copy answer").click()
    expect(page.get_by_role("button", name="Copied")).to_be_visible()
    page.locator("#logout").click()
    expect(page.locator("#welcome")).to_be_visible()
    expect(page.locator("#logout")).to_be_hidden()
    page.reload()
    expect(page.locator("#welcome")).to_be_visible()

def test_quick_actions_and_network_failure_message(page):
    page.locator("#demo").click()
    expect(page.locator("#title")).to_have_text("Retrieval field notes.pdf")
    expect(page.locator("#quick-summary")).to_be_visible()
    page.evaluate("""async () => {
      const bytes = await (await fetch('/assets/retrieval-notes.pdf')).blob();
      const file = new File([bytes], 'dropped-notes.pdf', {type:'application/pdf'});
      const transfer = new DataTransfer(); transfer.items.add(file);
      document.querySelector('#dropzone').dispatchEvent(new DragEvent('drop', {bubbles:true, dataTransfer:transfer}));
    }""")
    expect(page.locator("#title")).to_have_text("dropped-notes.pdf")
    page.locator("#quick-summary").click()
    expect(page.locator("#question")).to_have_value("Summarize this PDF in 100 words.")
    page.locator("#quick-quiz").click()
    expect(page.locator("#question")).to_have_value("Prepare a 5-question multiple-choice quiz from this PDF with an answer key.")
    expect(page.locator("#question-count")).not_to_have_text("0 / 500")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.route("**/api/auth/logout", lambda route: route.abort())
    page.locator("#logout").click()
    expect(page.locator("#status")).to_contain_text("Cannot reach StudyForge")
    expect(page.locator("#workspace")).to_be_visible()
    page.unroute("**/api/auth/logout")
    page.locator("#logout").click()
    expect(page.locator("#welcome")).to_be_visible()


def test_browser_login_validation_revision_and_delete(page):
    page.locator("#email").fill("actions@example.org")
    page.locator("#password").fill("safe-password-123")
    page.get_by_role("button", name="Create account").click()
    expect(page.locator("#identity")).to_have_text("actions@example.org")
    page.locator("#sample").click()
    expect(page.locator("#title")).to_have_text("Retrieval field notes.pdf")
    page.locator("#practicetab").click()
    expect(page.locator("#review")).to_be_visible()
    expect(page.locator("#drill")).to_contain_text("Page")
    page.locator("#asktab").click()
    expect(page.locator("#qa")).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#remove").click()
    expect(page.locator("#title")).to_have_text("Your reading room")
    page.locator("#logout").click()
    expect(page.locator("#welcome")).to_be_visible()
    page.locator("#email").fill("actions@example.org")
    page.locator("#password").fill("wrong-password")
    page.get_by_role("button", name="Sign in").click()
    expect(page.locator("#status")).to_contain_text("incorrect")
    page.locator("#password").fill("safe-password-123")
    page.get_by_role("button", name="Sign in").click()
    expect(page.locator("#identity")).to_have_text("actions@example.org")
    expect(page.locator("#title")).to_have_text("Your reading room")


def test_evaluation_page_shows_metrics_and_all_cases(page, live_server):
    page.goto(live_server + "/evaluation")
    expect(page.locator("#top-score")).to_have_text("7/7")
    expect(page.locator("#abstain-score")).to_have_text("2/2")
    expect(page.locator("#mrr")).to_have_text("1.00")
    expect(page.locator("#case-rows tr")).to_have_count(9)
    expect(page.locator(".answer-boundary")).to_contain_text("does not assign them a score")
    expect(page.locator("#ambient-canvas")).to_be_attached()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator(".table-hint")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator(".table-wrap").evaluate("(el) => el.scrollWidth > el.clientWidth")


def test_opening_is_interactive_and_can_be_replayed(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(BRAVE), headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(live_server)
        expect(page.locator("#opening")).to_be_visible()
        page.locator("#opening").click(position={"x": 500, "y": 300})
        expect(page.locator("#opening")).to_have_class(__import__("re").compile("is-hit"))
        page.locator("#opening-enter").click()
        expect(page.locator("#opening")).to_be_hidden(timeout=3000)
        page.locator("#replay-opening").click()
        expect(page.locator("#opening")).to_be_visible()
        page.locator("#opening-skip").click()
        expect(page.locator("#opening")).to_be_hidden()
        page.reload()
        expect(page.locator("#opening")).to_be_hidden()
        browser.close()

def test_opening_respects_reduced_motion(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(BRAVE), headless=True)
        page = browser.new_page(reduced_motion="reduce")
        page.goto(live_server)
        expect(page.locator("#opening")).to_be_hidden()
        browser.close()
