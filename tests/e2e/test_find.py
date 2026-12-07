from __future__ import annotations

import logging
import re
import time
from urllib.parse import urlparse

from playwright.sync_api import expect

STRICT_PREVIEW_TARGET_SECONDS = 3.0
logger = logging.getLogger("anvay.e2e.performance")


def test_find_filter_preview_download_flag_and_empty_state(page, base_url, action_timeout, choose_select_option):
    """Covers the Tier 1 Find journey at both configured viewports."""
    page.goto(base_url)
    choose_select_option(page, "branch-select", ("CSE", "Computer Science and Engineering"))
    choose_select_option(page, "semester-select", ("5", "Semester 5"))
    choose_select_option(page, "subject-select", ("Database Management Systems", "DBMS"))

    search = page.get_by_test_id("find-search-input")
    rows = page.get_by_test_id("find-result-row")
    search.fill("DBMS")
    assert rows.count() >= 4, "The seeded DBMS catalogue should expose its 2021-2024 paper results."
    choose_select_option(page, "filter-year", ("2023",))
    choose_select_option(page, "filter-type", ("pyq", "PYQ"))
    choose_select_option(page, "filter-exam-session", ("Nov 2023",))
    expect(rows.first).to_be_visible()
    expect(rows.first).to_contain_text("DBMS 2023")
    assert rows.count() == 1, "Combined year/type/session filters should leave the seeded DBMS 2023 paper."

    search.fill("ANVAY-EMPTY-RESULT-CHECK")
    expect(rows).to_have_count(0)
    # Section 7.7 has no empty-state test ID. Use an accessible status role and do not
    # assume exact UI copy; add a dedicated Part 3 test ID if that contract differs.
    empty_status = page.get_by_role("status").first
    expect(empty_status).to_be_visible()
    assert empty_status.inner_text().strip(), "The empty state must have a non-empty accessible message."

    search.fill("DBMS 2023")
    expect(rows.first).to_be_visible()
    row = rows.first
    # TODO(Part3): 7.7 has no preview-button ID; this uses the result-row click gesture.
    started = time.perf_counter()
    row.click(timeout=action_timeout)
    viewer = page.get_by_test_id("pdf-viewer")
    expect(viewer).to_be_visible()
    first_page = viewer.locator("canvas").first  # pdf.js is specified in ANVAY_CONTEXT.md.
    expect(first_page).to_be_visible()
    dimensions = first_page.evaluate("canvas => ({width:canvas.width, height:canvas.height})")
    assert dimensions["width"] > 0 and dimensions["height"] > 0, "The first PDF page canvas must be rendered."
    elapsed = time.perf_counter() - started
    logger.info("PDF first-page preview: %.3fs (strict target: %.3fs)", elapsed, STRICT_PREVIEW_TARGET_SECONDS)
    assert elapsed <= STRICT_PREVIEW_TARGET_SECONDS, (
        f"First PDF page took {elapsed:.3f}s; strict target is {STRICT_PREVIEW_TARGET_SECONDS:.3f}s."
    )

    with page.expect_download(timeout=action_timeout) as download_info:
        page.get_by_test_id("download-button").click()
    assert download_info.value.suggested_filename.lower().endswith(".pdf")

    flag_path = re.compile(r"/api/resources/[^/]+/flags$")
    with page.expect_response(
        lambda response: response.request.method == "POST" and flag_path.search(urlparse(response.url).path),
        timeout=action_timeout,
    ) as flag_response:
        page.get_by_test_id("flag-button").first.click()
    assert 200 <= flag_response.value.status < 300, f"Flag request returned HTTP {flag_response.value.status}"
