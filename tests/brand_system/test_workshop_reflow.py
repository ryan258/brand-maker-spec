"""Nested brief forms must fit a phone viewport without hiding overflow."""

from pathlib import Path

import pytest

from brand_maker.workshop_web import BRIEF_PANEL


def test_brief_forms_reflow_at_phone_width():
    sync_api = pytest.importorskip("playwright.sync_api")
    import brand_maker

    css = (Path(brand_maker.__file__).parent / "static" / "workshop.css").read_text()
    document = (
        '<!doctype html><html lang="en"><head><meta name="viewport" '
        'content="width=device-width, initial-scale=1"><style>'
        + css
        + "</style></head><body><main>"
        + BRIEF_PANEL
        + "</main></body></html>"
    )
    with sync_api.sync_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).is_file():
            pytest.skip(
                "Existing Playwright Chromium executable is unavailable; "
                "do not install implicitly"
            )
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 800})
            page.route("**/*", lambda route: route.abort())
            page.set_content(document)
            for expanded in (False, True):
                page.locator(".brief-panel details").evaluate(
                    "(el, value) => el.open = value", expanded
                )
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= window.innerWidth"
                )
                for form_id in ("brief-form", "evidence-form"):
                    assert page.locator("#" + form_id).evaluate(
                        "el => el.scrollWidth <= el.clientWidth"
                    )
                assert page.locator("#evidence-privacy").is_visible()
                assert page.locator("#evidence-title").is_visible()
        finally:
            browser.close()
