"""Tests for the Playwright CAS authenticator's failure-screenshot helper."""

import logging

from upv_auto.adapters import playwright_auth
from upv_auto.adapters.playwright_auth import PlaywrightCasAuthenticator


class FakePage:
    """Stand-in page whose screenshot always times out, like a hung page."""

    def __init__(self) -> None:
        self.screenshot_calls: list[dict] = []

    def screenshot(self, **kwargs):
        self.screenshot_calls.append(kwargs)
        raise TimeoutError("Page.screenshot: Timeout 5000ms exceeded.")


def test_save_screenshot_timeout_logs_single_warning_without_traceback(
    monkeypatch, tmp_path, caplog
):
    # Keep the artifacts dir inside the test's tmp_path so no real folder is made.
    monkeypatch.setattr(playwright_auth, "ARTIFACTS_DIR", tmp_path / "artifacts")
    page = FakePage()
    authenticator = PlaywrightCasAuthenticator()

    with caplog.at_level(logging.WARNING, logger="upv_auto.adapters.playwright_auth"):
        # Must not propagate.
        authenticator._save_screenshot(page)  # noqa: SLF001 - exercising the helper directly

    assert len(page.screenshot_calls) == 1
    assert page.screenshot_calls[0]["timeout"] == 5000
    assert "path" in page.screenshot_calls[0]

    warnings = [
        record
        for record in caplog.records
        if record.name == "upv_auto.adapters.playwright_auth"
        and record.levelno == logging.WARNING
    ]
    assert len(warnings) == 1
    record = warnings[0]
    assert record.exc_info is None
    message = record.getMessage()
    assert "TimeoutError" in message
    assert "Timeout 5000ms exceeded" in message
    assert "\n" not in message
    assert "Traceback" not in caplog.text
