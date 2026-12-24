# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Stage 0 probe: create one fictional contact in the public EspoCRM demo and verify it."""

import asyncio
import sys
import time
import uuid

from playwright.async_api import async_playwright

URL = "https://demo.us.espocrm.com/"
ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--js-flags=--max-old-space-size=512",
]


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tag = uuid.uuid4().hex[:6]
    want = {
        "firstName": "Anna",
        "lastName": f"Koval{tag}",
        "emailAddress": f"anna.{tag}@example.com",
        "phoneNumber": "+12025550143",
    }
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chromium", headless=True, args=ARGS)
        ctx = None
        try:
            ctx = await browser.new_context(viewport={"width": 1280, "height": 800})
            page = await ctx.new_page()
            page.set_default_timeout(12000)
            t = time.monotonic()
            await page.goto(URL)
            await page.locator("#btn-login").click()
            await page.locator(
                '#global-search-input, .navbar, #main .dashlet, a[href="#Contact"]'
            ).first.wait_for(state="attached")
            print("login", round(time.monotonic() - t, 1), "s")
            t = time.monotonic()
            await page.goto(URL + "#Contact/create")
            await page.locator('[data-action="save"]').first.wait_for()
            for name, value in want.items():
                box = page.locator(f'input[data-name="{name}"], input.{name}').first
                if not await box.count():
                    box = page.locator(f'.field[data-name="{name}"] input').last
                await box.fill(value)
                print(name, "->", await box.input_value())
            await page.screenshot(path=".artifacts/espo_form.png")
            await page.locator('[data-action="save"]').first.click()
            await page.wait_for_url("**/#Contact/view/**")
            print("saved", page.url, round(time.monotonic() - t, 1), "s")
            await page.reload()
            await page.locator('.field[data-name="emailAddress"]').first.wait_for()
            text = await page.locator("#main").inner_text()
            await page.screenshot(path=".artifacts/espo_saved.png")
            ok = {k: v in text for k, v in want.items() if k != "phoneNumber"}
            ok["phoneNumber"] = "2025550143" in "".join(c for c in text if c.isdigit())
            print("verify", ok)
            return 0 if all(ok.values()) else 1
        except Exception:
            await page.screenshot(path=".artifacts/espo_error.png")
            print(
                "inputs",
                await page.eval_on_selector_all(
                    "input,button,select", "e=>e.slice(0,30).map(x=>x.outerHTML.slice(0,130))"
                ),
            )
            raise
        finally:
            if ctx:
                await ctx.close()
            await browser.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
