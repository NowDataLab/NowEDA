from pathlib import Path

import pytest

pytest.importorskip("pytest_playwright")
from playwright.sync_api import expect


REPOSITORY = Path(__file__).resolve().parents[1]
PYTHON_TIMEOUT = 90_000


@pytest.fixture
def opened_demo(page, sandbox_url):
    page.goto(sandbox_url, wait_until="domcontentloaded")
    expect(page.get_by_role("button", name="Run example")).to_be_enabled()
    return page


def run_python(page, code=None, *, error=False):
    if code is not None:
        page.get_by_label("Example Python code").fill(code)
    page.get_by_role("button", name="Run example").click()
    message = (
        "Python reported an error. Review the output and try again."
        if error else "Run complete."
    )
    status = page.get_by_role("status")
    output = page.locator("#sandbox-output")
    expect(page.locator("#sandbox-run")).to_have_text("Run example", timeout=PYTHON_TIMEOUT)
    assert status.inner_text() == message, output.inner_text()
    return output.text_content().rstrip("\n")


def sandbox_workers(page):
    return [worker for worker in page.workers if worker.url.endswith("/sandbox-worker.js")]


def test_starts_idle_with_the_readme_example(opened_demo):
    page = opened_demo
    readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")
    stats_section = readme.split("### 1. `stats_eda()`", 1)[1]
    starter = stats_section.split("```python\n", 1)[1].split("```", 1)[0]
    expect(page.get_by_label("Example Python code")).to_have_value(starter.strip())
    expect(page.get_by_role("status")).to_contain_text("The first run loads Python and pandas")
    expect(page.locator("#sandbox-output")).to_have_text("Select Run example to see the report.")
    assert not sandbox_workers(page)


def test_blank_editor_focuses_the_code_without_starting_python(opened_demo):
    page = opened_demo
    editor = page.get_by_label("Example Python code")
    editor.fill(" \n ")
    page.get_by_role("button", name="Run example").click()
    expect(page.get_by_role("status")).to_have_text("Enter Python code to run.")
    expect(editor).to_be_focused()
    expect(page.get_by_role("button", name="Run example")).to_be_enabled()
    assert not sandbox_workers(page)


def test_real_noweda_reports_findings_and_reacts_to_edited_data(opened_demo):
    page = opened_demo
    starter = page.get_by_label("Example Python code").input_value()
    report = run_python(page)
    assert "Findings to review" in report
    assert "1 repeated row" in report
    assert "missing in 1 of 4 rows (25.0%)" in report
    worker, = sandbox_workers(page)

    edited = starter.replace("[101, 102, 102, 103]", "[101, 102, 104, 103]")
    edited = edited.replace("25.0, None", "25.0, 12.0")
    report = run_python(page, edited + "\nprint('NowEDA version:', noweda.__version__)")
    assert "Findings to review" in report
    assert "1 repeated row" not in report
    assert "missing in 1 of 4 rows" not in report
    version = report.split("NowEDA version: ", 1)[1].splitlines()[0]
    expect(page.get_by_text(f"The demo uses NowEDA {version} ", exact=False)).to_be_visible()
    assert sandbox_workers(page) == [worker]


def test_keyboard_users_can_run_python_and_focus_the_output(opened_demo):
    page = opened_demo
    editor = page.get_by_label("Example Python code")
    editor.fill('print("Keyboard run complete")')
    run_button = page.get_by_role("button", name="Run example")
    tab_key = "Tab"
    editor.press(tab_key)
    if not run_button.evaluate("button => button === document.activeElement"):
        # Exercise full keyboard navigation when the engine's plain Tab skips buttons.
        tab_key = "Alt+Tab"
        editor.press(tab_key)
    expect(run_button).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_have_text("Run complete.", timeout=PYTHON_TIMEOUT)
    expect(run_button).to_be_focused()
    page.keyboard.press(tab_key)
    output = page.locator("#sandbox-output")
    expect(output).to_be_focused()
    expect(output).to_have_text("Keyboard run complete")


def test_reruns_have_fresh_python_variables_and_render_text_safely(opened_demo):
    page = opened_demo
    code = """import sys
temporary_value = 7
print("\\x1b[31m<em>stdout</em>\\x1b[0m")
print("stderr marker", file=sys.stderr)
"""
    report = run_python(page, code)
    assert report == "<em>stdout</em>\nstderr marker"
    expect(page.locator("#sandbox-output em")).to_have_count(0)
    assert run_python(page, "print('temporary_value' in globals())") == "False"
    assert run_python(page, "answer = 42") == "The example produced no output."


def test_python_errors_leave_the_editor_usable(opened_demo):
    page = opened_demo
    assert "SyntaxError" in run_python(page, "def broken(:", error=True)
    assert "ValueError: test error" in run_python(page, 'raise ValueError("test error")', error=True)
    assert run_python(page, 'print("recovered")') == "recovered"


def test_output_is_bounded_and_resets_on_the_next_run(opened_demo):
    page = opened_demo
    report = run_python(page, 'print("x" * 70_000)\nprint("past the limit")')
    assert report == "x" * 60_000 + "\n[Output truncated]"
    assert run_python(page, 'print("short output")') == "short output"


def test_can_stop_a_running_worker_and_start_a_new_one(opened_demo):
    page = opened_demo
    page.get_by_label("Example Python code").fill("while True:\n    pass")
    page.get_by_role("button", name="Run example").click()
    expect(page.get_by_role("status")).to_have_text("Running Python…", timeout=PYTHON_TIMEOUT)
    worker, = sandbox_workers(page)
    with worker.expect_event("close"):
        page.get_by_role("button", name="Stop").click()
    expect(page.get_by_role("status")).to_have_text("Run stopped.")
    assert run_python(page, 'print("restarted")') == "restarted"
    replacement, = sandbox_workers(page)
    assert replacement is not worker


def test_can_stop_loading_without_accepting_messages_from_the_old_worker(page, sandbox_url):
    page.add_init_script("""const BrowserWorker = window.Worker;
    class PendingSandbox extends EventTarget {
      constructor() { super(); (window.demoWorkers ??= []).push(this); }
      postMessage() {}
      terminate() { this.stopped = true; }
    }
    window.Worker = function (url, options) {
      if (String(url).endsWith("/sandbox-worker.js")) return new PendingSandbox();
      return new BrowserWorker(url, options);
    };""")
    page.goto(sandbox_url, wait_until="domcontentloaded")
    page.get_by_role("button", name="Run example").click()
    expect(page.get_by_role("status")).to_have_text("Loading Python and pandas…")
    page.get_by_role("button", name="Stop").click()
    expect(page.get_by_role("status")).to_have_text("Run stopped.")
    assert page.evaluate("demoWorkers[0].stopped")

    page.get_by_role("button", name="Run example").click()
    page.evaluate("""demoWorkers[0].dispatchEvent(new MessageEvent("message", {
      data: { type: "result", output: "stale output" },
    }));
    demoWorkers[0].dispatchEvent(new Event("error"));""")
    expect(page.get_by_role("button", name="Stop")).to_be_visible()
    expect(page.locator("#sandbox-output")).to_be_empty()


@pytest.mark.parametrize("download", [
    "https://cdn.jsdelivr.net/pyodide/**/pyodide.mjs",
    "https://files.pythonhosted.org/**/noweda-*.whl",
], ids=["python-runtime", "noweda-wheel"])
def test_failed_download_can_be_retried(opened_demo, download):
    page = opened_demo
    # Respond with an HTTP error so the worker's fetch settles in all three engines.
    page.context.route(download, lambda route: route.fulfill(
        status=503,
        headers={"Access-Control-Allow-Origin": "*"},
        body="Download temporarily unavailable",
    ))
    page.get_by_role("button", name="Run example").click()
    expect(page.locator("#sandbox-run")).to_have_text("Run example", timeout=PYTHON_TIMEOUT)
    output = page.locator("#sandbox-output").text_content()
    status = page.get_by_role("status").inner_text()
    assert status == "The environment could not load. Check your connection and try again.", output
    assert output.strip()

    page.context.unroute(download)
    assert "1 repeated row" in run_python(page)


def test_worker_creation_failure_has_a_recoverable_message(page, sandbox_url):
    page.add_init_script("""const BrowserWorker = window.Worker;
    window.Worker = function (url, options) {
      if (String(url).endsWith("/sandbox-worker.js")) throw new Error("Worker blocked");
      return new BrowserWorker(url, options);
    };""")
    page.goto(sandbox_url, wait_until="domcontentloaded")
    page.get_by_role("button", name="Run example").click()
    expect(page.get_by_role("status")).to_have_text(
        "The Python worker could not start. Try again or use the Quick Start."
    )
    expect(page.get_by_role("button", name="Run example")).to_be_enabled()


def test_worker_script_load_failure_can_be_retried(opened_demo):
    page = opened_demo
    worker_script = "**/sandbox-worker.js"
    page.context.route(worker_script, lambda route: route.fulfill(status=503))
    page.get_by_role("button", name="Run example").click()
    expect(page.get_by_role("status")).to_have_text(
        "The Python worker could not start. Try again or use the Quick Start."
    )
    page.context.unroute(worker_script)
    assert "1 repeated row" in run_python(page)


@pytest.mark.parametrize("missing_feature", ["Worker", "WebAssembly"])
def test_missing_browser_features_show_the_quick_start_fallback(page, sandbox_url, missing_feature):
    page.add_init_script(f"window.{missing_feature} = undefined;")
    page.goto(sandbox_url, wait_until="domcontentloaded")
    expect(page.get_by_role("status")).to_have_text(
        "Use the Quick Start to run this example in your Python environment."
    )
    expect(page.get_by_role("button", name="Run example")).to_be_disabled()


def test_javascript_disabled_has_a_working_quick_start_link(browser, sandbox_url):
    with browser.new_context(java_script_enabled=False) as context:
        page = context.new_page()
        page.goto(sandbox_url, wait_until="domcontentloaded")
        expect(page.get_by_role("button", name="Run example")).to_be_disabled()
        link = page.locator("noscript").get_by_role("link", name="Quick Start")
        expect(link).to_be_visible()
        link.click()
        expect(page).to_have_url(sandbox_url.replace("try-noweda/", "quickstart/"))
        expect(page.get_by_role("heading", name="Quick Start with NowEDA")).to_be_visible()


@pytest.mark.parametrize("width", [390, 1280])
@pytest.mark.parametrize("scheme", ["default", "slate"])
def test_output_stacks_below_the_editor_on_mobile_and_desktop(opened_demo, width, scheme):
    page = opened_demo
    page.set_viewport_size({"width": width, "height": 900})
    page.evaluate("scheme => document.body.dataset.mdColorScheme = scheme", scheme)
    editor = page.get_by_label("Example Python code")
    output = page.locator("#sandbox-output")
    expect(editor).to_be_visible()
    expect(output).to_be_visible()
    expect(output).to_have_attribute("tabindex", "0")
    background = editor.evaluate("element => getComputedStyle(element).backgroundColor")
    other_scheme = "slate" if scheme == "default" else "default"
    page.evaluate("scheme => document.body.dataset.mdColorScheme = scheme", other_scheme)
    assert editor.evaluate("element => getComputedStyle(element).backgroundColor") != background
    assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
    run_button = page.get_by_role("button", name="Run example")
    editor_box, button_box, output_box = editor.bounding_box(), run_button.bounding_box(), output.bounding_box()
    assert editor_box["y"] + editor_box["height"] <= button_box["y"]
    assert button_box["y"] + button_box["height"] <= output_box["y"]
    assert output_box["x"] == pytest.approx(editor_box["x"], abs=1)
    assert output_box["width"] == pytest.approx(editor_box["width"], abs=1)
