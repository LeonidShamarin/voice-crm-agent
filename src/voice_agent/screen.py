# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Sends the CRM screen to the user."""

import contextlib

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

SIZE = {"width": 1100, "height": 700}


@contextlib.asynccontextmanager
async def screencast(page: Page, on_jpeg):
    """Frames arrive only when the page repaints, so the first one is a plain screenshot."""
    on_jpeg(await page.screenshot(type="jpeg", quality=70))
    await page.screencast.start(on_frame=lambda f: on_jpeg(f["data"]), quality=70, size=SIZE)
    try:
        yield
    finally:
        with contextlib.suppress(PlaywrightError):
            await page.screencast.stop()
