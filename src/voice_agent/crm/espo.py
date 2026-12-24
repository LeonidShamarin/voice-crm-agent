# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""EspoCRM driven through its web interface. All selectors live in this file."""

import re
from urllib.parse import parse_qs, unquote_plus, urlsplit

from playwright.async_api import Browser, BrowserContext, Page
from playwright.async_api import Error as PlaywrightError

from .base import EXTRA_FIELDS, CrmError, Found, NoSuchCompany, SaveResult, Values

ESPO_FIELD = {
    "first_name": "firstName",
    "last_name": "lastName",
    "email": "emailAddress",
    "phone": "phoneNumber",
    "company": "accounts",
    "city": "addressCity",
    "country": "addressCountry",
    "note": "description",
}
CREATE = '#main a[data-action="create"]'
SAVE = '#main button[data-name="save"][data-action="save"]'
CANCEL = '#main button[data-name="cancel"][data-action="cancel"]'
MODAL = ".modal-dialog:visible"
COMPANY = '#main .field[data-name="accounts"]'
SUGGESTION = ".autocomplete-suggestions:visible .autocomplete-suggestion"
SEARCH = '#main .search-container input[data-name="textFilter"]'
ROWS = "#main tr.list-row"
MAX_FOUND = 5
# EspoCRM shows dates in the format of the user, so its own widgets write and read them.
SET_DATE = """([box, clock], [y, m, d, time]) => {
    const [hour, minute] = (time || '0:0').split(':').map(Number);
    const when = new Date(y, m - 1, d, hour, minute), $ = window.jQuery;
    $(box).datepicker('setDate', when).datepicker('hide').trigger('change');
    if (time) $(clock).timepicker('setTime', when).timepicker('hide'); else $(clock).val('');
    $(clock).trigger('change');
}"""
GET_DATE = """([box, clock]) => {
    const two = (n) => String(n).padStart(2, '0'), $ = window.jQuery;
    const day = box.value ? $(box).datepicker('getDate') : null;
    const s = clock.value ? $(clock).timepicker('getSecondsFromMidnight') : null;
    return {
        date: day ? `${day.getFullYear()}-${two(day.getMonth() + 1)}-${two(day.getDate())}` : '',
        time: s === null ? '' : `${two(Math.floor(s / 3600))}:${two(Math.floor(s / 60) % 60)}`,
    };
}"""
CLEAR_ERRORS = """() => {
    document.querySelectorAll('.has-error').forEach(e => e.classList.remove('has-error'));
    document.querySelectorAll('.popover').forEach(e => e.remove());
}"""
VIEWPORT = {"width": 1100, "height": 700}
TYPE_DELAY_MS = 12
SAVE_POLL_MS = 150
SAVE_TIMEOUT_MS = 15000


def _query(url: str) -> str:
    return parse_qs(urlsplit(url).query).get("q", [""])[0].lower()


class EspoDriver:
    def __init__(self, browser: Browser, url: str, username: str = "", password: str = ""):
        self._browser = browser
        self._url = url.rstrip("/") + "/"
        self._username = username
        self._password = password
        self._ctx: BrowserContext | None = None
        self.page: Page | None = None

    async def start(self) -> None:
        self._ctx = await self._browser.new_context(viewport=VIEWPORT, locale="en-US")
        self.page = await self._ctx.new_page()
        self.page.set_default_timeout(15000)
        try:
            await self.page.goto(self._url)
            await self.page.locator("#btn-login").wait_for()
            if self._username:
                await self.page.fill("#field-userName", self._username)
                await self.page.fill("#field-password", self._password)
            await self.page.locator("#btn-login").click()
            await self.page.locator('a[href="#Contact"]').first.wait_for(state="attached")
        except PlaywrightError as e:
            raise CrmError("The CRM did not open. It may be down or slow right now.") from e

    async def close(self) -> None:
        if self._ctx:
            ctx, self._ctx, self.page = self._ctx, None, None
            await ctx.close()

    def _input(self, name: str):
        if name == "phone":
            return self.page.locator("#main input.phone-number").first
        if name == "email":  # a contact may have several addresses, the first one is the main one
            return self.page.locator("#main input.email-address").first
        espo = ESPO_FIELD[name]
        if name == "note":
            return self.page.locator(f'#main textarea[data-name="{espo}"]').first
        return self.page.locator(
            f'input[data-name="{espo}"], .field[data-name="{espo}"] input:not([type="hidden"])'
        ).last

    async def _value(self, name: str) -> str:
        if name == "company":
            links = self.page.locator(f"{COMPANY} .link-container > *")
            return ", ".join(" ".join(t.split()) for t in await links.all_inner_texts())
        box = self._input(name)
        if name == "phone":  # the box hides the country code, the widget knows the full number
            full = await box.evaluate("el => (el.value && el.iti && el.iti.getNumber()) || ''")
            if full:
                return full
        return await box.input_value()

    async def _go_to_list(self) -> None:
        """Wait for the contact list, agreeing to leave an unsaved form if EspoCRM asks."""
        create = self.page.locator(CREATE).first
        leave = self.page.locator(MODAL).locator('[data-name="confirm"]')
        await create.or_(leave).first.wait_for()
        if await leave.count():
            await leave.first.click()
            await create.wait_for()

    async def _highlight(self, locator) -> None:
        await locator.evaluate(
            """el => {
                document.querySelectorAll('[data-va]').forEach(e => {
                    e.style.boxShadow = ''; e.removeAttribute('data-va'); });
                el.dataset.va = '1';
                el.style.boxShadow = '0 0 0 3px #f59e0b';
                el.scrollIntoView({block: 'center'});
            }"""
        )

    async def open_form(self) -> None:
        try:
            # A detour makes EspoCRM build a clean form even if one is already open.
            await self.page.goto(self._url + "#Contact")
            await self._go_to_list()
            await self.page.goto(self._url + "#Contact/create")
            await self._input("last_name").wait_for()
        except PlaywrightError as e:
            raise CrmError("The contact form did not open.") from e

    async def find(self, query: str) -> list[Found]:
        page = self.page
        try:
            await page.goto(self._url + "#Contact")
            await self._go_to_list()
            box = page.locator(SEARCH).first
            await self._highlight(box)
            await box.fill("")
            await box.press_sequentially(query, delay=TYPE_DELAY_MS)
            # The list is loading for the first time, too, and that answer has everybody in it.
            async with page.expect_response(
                lambda r: "/Contact?" in r.url and r.ok and query in unquote_plus(r.url)
            ):
                await box.press("Enter")
            await page.wait_for_timeout(300)  # the list is drawn after the answer
            await page.locator(f"{ROWS}, #main .no-data").first.wait_for()
            rows = page.locator(ROWS)
            return [await self._row(rows.nth(i)) for i in range(min(await rows.count(), MAX_FOUND))]
        except PlaywrightError as e:
            raise CrmError("The search did not work.") from e

    @staticmethod
    async def _row(row) -> Found:
        async def attribute(name: str) -> str:
            cell = row.locator(f"[{name}]").first
            return (await cell.get_attribute(name) or "") if await cell.count() else ""

        name = await row.locator('.cell[data-name="name"]').inner_text()
        return Found(
            await row.get_attribute("data-id") or "",
            " ".join(name.split()),
            await attribute("data-email-address"),
            await attribute("data-phone-number"),
        )

    async def open_record(self, record_id: str) -> Values:
        page = self.page
        try:
            # The detour through the list drops an unsaved form that may be open.
            await page.goto(self._url + "#Contact")
            await self._go_to_list()
            await page.goto(f"{self._url}#Contact/edit/{record_id}")
            await self._input("note").wait_for()
        except PlaywrightError as e:
            raise CrmError("The contact did not open for editing.") from e
        return await self.read_form()

    async def set_field(self, name: str, value: str) -> str:
        if name == "company":
            return await self._set_company(value)
        box = self._input(name)
        try:
            await self._highlight(box)
            await box.fill("")
            if name == "phone":
                # The country widget steals focus when "+" is typed, so paste the number.
                await box.fill(value)
            elif value:
                await box.press_sequentially(value, delay=TYPE_DELAY_MS)
            await box.dispatch_event("change")
            return await self._value(name)
        except PlaywrightError as e:
            raise CrmError(f"The field {name} could not be filled.") from e

    async def _set_company(self, value: str) -> str:
        """Pick an existing company. A company is never created here."""
        page, box = self.page, self.page.locator(f"{COMPANY} input.main-element").first
        try:
            await self._highlight(box)
            links = page.locator(f'{COMPANY} [data-action="clearLink"]')
            for _ in range(min(await links.count(), 5)):
                await links.first.click()
            if not value:
                return await self._value("company")
            await box.fill("")
            async with page.expect_response(
                lambda r: "/Account?" in r.url and _query(r.url) == value.lower()
            ):
                await box.press_sequentially(value, delay=TYPE_DELAY_MS)
            await page.wait_for_timeout(200)  # the list is drawn after the answer
            found = page.locator(SUGGESTION)
            names = [" ".join(t.split()) for t in await found.all_inner_texts()]
            same = [i for i, n in enumerate(names) if n.lower() == value.lower()]
            if not same:
                await box.fill("")
                await box.blur()  # Escape would ask to leave the form
                raise NoSuchCompany(names[:3])
            await found.nth(same[0]).click()
            return await self._value("company")
        except PlaywrightError as e:
            raise CrmError("The field company could not be filled.") from e

    async def create_company(self, name: str) -> str:
        page = self.page
        try:
            await page.locator(f'{COMPANY} [data-action="selectLink"]').click()
            await page.locator(MODAL).locator('[data-name="create"]').click()
            box = page.locator(MODAL).locator('input[data-name="name"]').last
            await box.press_sequentially(name, delay=TYPE_DELAY_MS)
            await page.locator(MODAL).last.locator('[data-name="save"]').click()
            await box.wait_for(state="detached")
            link = page.locator(f"{COMPANY} .link-container > *").first
            await link.wait_for()
            return await self._value("company")
        except PlaywrightError as e:
            raise CrmError("The company could not be created.") from e

    async def read_form(self) -> Values:
        try:
            return {n: (await self._value(n)).strip() for n in ESPO_FIELD}
        except PlaywrightError as e:
            raise CrmError("The contact form is not on the screen.") from e

    async def _errors(self) -> list[str]:
        texts = await self.page.locator(".popover").all_inner_texts()
        return [t.strip() for t in texts if t.strip()]

    async def save(self, allow_duplicate: bool = False) -> SaveResult:
        page = self.page
        button = page.locator(SAVE).first
        try:
            await self._highlight(button)
            # Marks of an earlier rejection stay on the page and would look like a new one.
            await page.evaluate(CLEAR_ERRORS)
            await button.click()
        except PlaywrightError as e:
            # The click may have reached the page, so the outcome is not known.
            return SaveResult("unknown", messages=[type(e).__name__])
        duplicate_accepted = False
        for _ in range(SAVE_TIMEOUT_MS // SAVE_POLL_MS):
            try:
                if m := re.search(r"#Contact/view/(\w+)", page.url):
                    return SaveResult("saved", record_id=m[1])
                modal = page.locator(MODAL).filter(has=page.locator('[data-name="save"]'))
                if await modal.count() and not duplicate_accepted:
                    if not allow_duplicate:
                        found = await modal.locator("tbody tr, .list-row").all_inner_texts()
                        await modal.locator('[data-name="cancel"]').first.click()
                        await modal.wait_for(state="hidden")
                        return SaveResult(
                            "duplicate", messages=[" ".join(t.split()) for t in found][:3]
                        )
                    await modal.locator('[data-name="save"]').first.click()
                    duplicate_accepted = True
                elif await page.locator(".has-error").count():
                    return SaveResult("invalid", messages=await self._errors())
                await page.wait_for_timeout(SAVE_POLL_MS)
            except PlaywrightError as e:
                return SaveResult("unknown", messages=[type(e).__name__])
        return SaveResult("unknown", messages=["timeout"])

    async def read_record(self, record_id: str) -> Values:
        """Reload the page so the values come from the server, not from the form's memory."""
        page = self.page
        try:
            await page.goto(f"{self._url}#Contact/view/{record_id}")
            await page.reload()
            await page.locator('.field[data-name="emailAddress"]').first.wait_for()
            stored = {}
            for field, attribute in (
                ("email", "data-email-address"),
                ("phone", "data-phone-number"),
            ):
                cell = page.locator(f'.field[data-name="{ESPO_FIELD[field]}"] [{attribute}]').first
                stored[field] = await cell.get_attribute(attribute) if await cell.count() else ""
            # City and country are joined in the view, but separate in the edit form.
            await page.goto(f"{self._url}#Contact/edit/{record_id}")
            await self._input("note").wait_for()
            for field in ("first_name", "last_name", *EXTRA_FIELDS):
                stored[field] = (await self._value(field)).strip()
            # The view would also show "Mrs." and a middle name.
            stored["name"] = f"{stored.pop('first_name')} {stored.pop('last_name')}".strip()
            await page.locator(CANCEL).first.click()
            await page.wait_for_url(re.compile(rf"#Contact/view/{record_id}"))
            await page.locator('.field[data-name="name"]').first.wait_for()
            return stored
        except PlaywrightError as e:
            raise CrmError("The saved record could not be opened for checking.") from e

    async def discard(self) -> None:
        try:
            button = self.page.locator(CANCEL).first
            if await button.count() and "/edit/" not in self.page.url:
                await button.click()
            else:  # the form has already gone, for example after an earlier slow cancel
                await self.page.goto(self._url + "#Contact")
            await self._go_to_list()
        except PlaywrightError as e:
            raise CrmError("The contact list did not open after cancelling.") from e

    # --- reminders: a task of the contact, with a pop-up at its time -----------------------

    def _task(self, name: str):
        return self.page.locator(MODAL).last.locator(f'[data-name="{name}"]').last

    async def _task_date(self) -> list:
        boxes = [self._task("dateEnd"), self._task("dateEnd-time")]
        return [await box.element_handle() for box in boxes]

    async def open_reminder(self, record_id: str) -> None:
        page = self.page
        await self.discard_reminder()  # one that is open for somebody else
        try:
            await page.goto(self._url + "#Contact")
            await self._go_to_list()
            await page.goto(f"{self._url}#Contact/view/{record_id}")
            button = page.locator('#main [data-action="createTask"]').first
            await button.wait_for(state="attached")
            await button.dispatch_event("click")
            await self._task("dateEnd-time").wait_for()
            await page.wait_for_timeout(300)  # the form is put together after it is shown
        except PlaywrightError as e:
            raise CrmError("The reminder form did not open.") from e

    async def fill_reminder(self, values: Values) -> Values:
        page = self.page
        try:
            box = page.locator(MODAL).last.locator('input[data-name="name"]')
            await self._highlight(box)
            await box.fill("")
            await box.press_sequentially(values["task"], delay=TYPE_DELAY_MS)
            await box.dispatch_event("change")
            day = [*map(int, values["date"].split("-")), values["time"]]
            await page.evaluate(
                f"([boxes, day]) => ({SET_DATE})(boxes, day)", [await self._task_date(), day]
            )
            popups = page.locator(MODAL).last.locator('.field[data-name="reminders"]')
            if not await popups.locator("select").count():
                await popups.locator('[data-action="addReminder"]').click()
        except PlaywrightError as e:
            raise CrmError("The reminder form could not be filled.") from e
        return await self.read_reminder_form()

    async def _reminder_values(self, scope) -> Values:
        when = await self.page.evaluate(
            GET_DATE,
            [
                await scope.locator(f'input[data-name="{n}"]').first.element_handle()
                for n in ("dateEnd", "dateEnd-time")
            ],
        )
        contact = await scope.locator('input[data-name="parentName"]').first.input_value()
        task = await scope.locator('input[data-name="name"]').first.input_value()
        return {"contact": " ".join(contact.split()), "task": task.strip(), **when}

    async def read_reminder_form(self) -> Values:
        try:
            form = self.page.locator(MODAL).last
            if not await form.count():
                raise CrmError("The reminder form is not on the screen.")
            return await self._reminder_values(form)
        except PlaywrightError as e:
            raise CrmError("The reminder form is not on the screen.") from e

    async def save_reminder(self) -> SaveResult:
        page = self.page
        try:
            button = page.locator(MODAL).last.locator('button[data-name="save"]')
            await self._highlight(button)
            async with page.expect_response(
                lambda r: r.request.method == "POST" and r.url.endswith("/api/v1/Task")
            ) as answer:
                await button.click()
                for _ in range(10):  # a rejected form sends nothing
                    await page.wait_for_timeout(SAVE_POLL_MS)
                    if answer.is_done():
                        break
                    if await page.locator(MODAL).last.locator(".has-error").count():
                        raise _Rejected
            response = await answer.value
            if not response.ok:
                known = 400 <= response.status < 500
                return SaveResult(
                    "invalid" if known else "unknown", messages=[str(response.status)]
                )
            record_id = (await response.json()).get("id")
            return SaveResult("saved" if record_id else "unknown", record_id=record_id)
        except _Rejected:
            return SaveResult("invalid", messages=await self._errors())
        except PlaywrightError as e:
            return SaveResult("unknown", messages=[type(e).__name__])

    async def read_reminder(self, record_id: str) -> Values:
        page = self.page
        try:
            await page.goto(f"{self._url}#Task/view/{record_id}")
            await page.reload()
            await page.locator('#main .field[data-name="name"]').first.wait_for()
            await page.goto(f"{self._url}#Task/edit/{record_id}")
            await page.locator('#main input[data-name="dateEnd-time"]').first.wait_for()
            await page.wait_for_timeout(300)
            stored = await self._reminder_values(page.locator("#main"))
            await page.locator(CANCEL).first.click()
            await page.wait_for_url(re.compile(rf"#Task/view/{record_id}"))
            return stored
        except PlaywrightError as e:
            raise CrmError("The saved reminder could not be opened for checking.") from e

    async def discard_reminder(self) -> None:
        page = self.page
        try:
            button = page.locator(MODAL).last.locator('button[data-name="cancel"]')
            if await button.count():
                await button.click()
                await button.wait_for(state="detached")
        except PlaywrightError as e:
            raise CrmError("The reminder form did not close.") from e


class _Rejected(Exception):
    """The CRM did not accept the form."""
