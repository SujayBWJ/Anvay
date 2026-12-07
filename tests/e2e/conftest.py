from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
VIEWPORTS = [
    pytest.param(("desktop", {"width": 1280, "height": 800}), id="desktop-1280x800"),
    pytest.param(("mobile", {"width": 360, "height": 740}), id="mobile-360x740"),
]


def pytest_addoption(parser):
    parser.addoption("--slow", action="store_true", default=False,
                     help="Use longer browser action timeouts for a slow local machine; strict timing assertions remain unchanged.")
    parser.addoption("--base-url", default=os.environ.get("ANVAY_BASE_URL", "http://localhost:5173"),
                     help="Frontend URL (default: ANVAY_BASE_URL or http://localhost:5173).")
    parser.addoption("--api-url", default=os.environ.get("ANVAY_API_URL", "http://localhost:8000"),
                     help="Backend URL (default: ANVAY_API_URL or http://localhost:8000).")


@pytest.fixture(scope="session")
def base_url(pytestconfig):
    return pytestconfig.getoption("--base-url").rstrip("/")


@pytest.fixture(scope="session")
def api_url(pytestconfig):
    return pytestconfig.getoption("--api-url").rstrip("/")


def _get(url: str, timeout: float = 2.0) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, response.read()


@pytest.fixture(scope="session", autouse=True)
def app_and_seed_ready(api_url):
    """Stop with a non-zero BLOCKED result instead of silently skipping E2E journeys."""
    try:
        status, body = _get(f"{api_url}/api/health")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        pytest.exit(
            f"BLOCKED: ANVAY API is unavailable at {api_url}/api/health ({exc}). "
            "Start the real application before running E2E tests; no tests were executed.",
            returncode=5,
        )
    if status != 200:
        pytest.exit(f"BLOCKED: API health returned HTTP {status}; no tests were executed.", returncode=5)

    try:
        seed_status, seed_body = _get(f"{api_url}/api/programmes")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        pytest.exit(
            f"BLOCKED: seeded catalogue check failed at {api_url}/api/programmes ({exc}); "
            "no tests were executed.", returncode=5,
        )
    if seed_status != 200 or not seed_body.strip():
        pytest.exit(
            f"BLOCKED: catalogue seed check returned HTTP {seed_status} or an empty body; "
            "load the seed data before running E2E tests.", returncode=5,
        )
    try:
        payload = json.loads(seed_body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        payload = None
    if isinstance(payload, list) and not payload:
        pytest.exit("BLOCKED: GET /api/programmes returned an empty list; load seed data first.", returncode=5)
    if isinstance(payload, dict) and not payload:
        pytest.exit("BLOCKED: GET /api/programmes returned an empty object; load seed data first.", returncode=5)


@pytest.fixture(scope="session")
def browser():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        pytest.exit(
            f"BLOCKED: Playwright Python package is missing ({exc}). Install the E2E requirements first.",
            returncode=5,
        )
    driver = sync_playwright().start()
    try:
        instance = driver.chromium.launch(headless=True)
    except Exception as exc:
        driver.stop()
        pytest.exit(
            f"BLOCKED: Playwright Chromium is unavailable ({exc}). Run `python -m playwright install chromium`.",
            returncode=5,
        )
    yield instance
    instance.close()
    driver.stop()


@pytest.fixture(params=VIEWPORTS)
def viewport(request):
    return request.param


@pytest.fixture
def page(browser, viewport, request):
    viewport_name, size = viewport
    context = browser.new_context(viewport=size, accept_downloads=True)
    page = context.new_page()
    timeout = 60_000 if request.config.getoption("--slow") else 30_000
    page.set_default_timeout(timeout)
    page.set_default_navigation_timeout(timeout)
    page._anvay_viewport_name = viewport_name
    yield page
    context.close()


@pytest.fixture
def guest_session(page, api_url, base_url):
    """Create the documented guest session; the browser context shares its cookie jar."""
    response = page.context.request.post(f"{api_url}/api/auth/guest")
    assert response.status == 200, f"POST /api/auth/guest returned HTTP {response.status}"
    body = response.json()
    assert body.get("status") == "guest", f"Expected documented Me.status='guest', got {body!r}"
    page.goto(base_url)
    from playwright.sync_api import expect
    expect(page.get_by_test_id("guest-banner")).to_be_visible()
    return body


@pytest.fixture
def project_id(guest_session):
    # TODO(Part2/Part3): context §7.4 names POST /api/projects but supplies no request
    # body; §7.7 has no project-create test ID. Do not guess a payload or selector.
    pytest.fail(
        "BLOCKED: project creation cannot be driven from the supplied contract. "
        "Part 2 must document the POST /api/projects request shape or Part 3 must add a project-create test ID."
    )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if not report.failed:
        return
    page = getattr(item, "funcargs", {}).get("page")
    if page is None or page.is_closed():
        return
    try:
        ARTIFACTS.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", item.nodeid)
        screenshot = ARTIFACTS / f"{safe_name}.png"
        page.screenshot(path=str(screenshot), full_page=True)
        logging.getLogger(__name__).error("Failure screenshot: %s", screenshot)
    except Exception:
        logging.getLogger(__name__).exception("Could not save E2E failure screenshot")

@pytest.fixture
def action_timeout(request):
    return 60_000 if request.config.getoption("--slow") else 30_000


@pytest.fixture
def choose_select_option():
    """Select a rendered native option while staying anchored to a specified test ID."""
    def choose(page, test_id: str, candidates: tuple[str, ...]) -> None:
        control = page.get_by_test_id(test_id)
        tag = control.evaluate("element => element.tagName")
        if tag != "SELECT":
            pytest.fail(f"TODO(Part3): {test_id} is not a native select; no custom-control contract was supplied.")
        options = control.locator("option").evaluate_all(
            "elements => elements.map(e => ({value:e.value, label:(e.label || e.textContent || '').trim()}))"
        )
        for candidate in candidates:
            for option in options:
                label, value = option["label"], option["value"]
                if candidate.casefold() in {label.casefold(), value.casefold()}:
                    control.select_option(value=value)
                    return
                if candidate.isdigit():
                    if candidate in re.findall(r"[A-Za-z0-9]+", label):
                        control.select_option(value=value)
                        return
                elif candidate.casefold() in label.casefold():
                    control.select_option(value=value)
                    return
        pytest.fail(f"Expected one of {candidates!r} in {test_id}; options were {options!r}")
    return choose