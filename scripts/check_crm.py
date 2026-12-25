# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Live check of the EspoCRM driver and the guarded tools, without any language model.

Runs against the local EspoCRM from docker-compose. Creates fictional contacts.
"""

import asyncio
import os
import sys
import uuid
from datetime import date, timedelta

import httpx

sys.path.insert(0, "src")
from playwright.async_api import async_playwright  # noqa: E402

from voice_agent.crm.espo import EspoDriver  # noqa: E402
from voice_agent.tools import ToolBox  # noqa: E402

URL = os.environ.get("ESPO_URL", "http://localhost:18089/")
failed = 0


def check(title: str, ok: bool, detail="") -> None:
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", title, "" if ok else detail)


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tag = uuid.uuid4().hex[:6]

    async def emit(kind, **k):
        if kind == "tool":
            print("    ", k["ms"], "ms", k["name"], k["args"], str(k["result"])[:160], flush=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chromium", headless=True)
        crm = EspoDriver(browser, URL, "admin", os.environ.get("ESPO_PASSWORD", "local-dev-only"))
        try:
            await crm.start()

            async def fill(box, last, mail, phone=""):
                await box.call("open_contact_form")
                for f, v in (
                    ("first_name", "Anna"),
                    ("last_name", last),
                    ("email", mail),
                    ("phone", phone),
                ):
                    if v:
                        await box.call("set_field", {"field": f, "value": v})

            async def confirm(box):
                r = await box.call("request_confirmation")
                box.agent_spoke()
                box.user_said("Yes")
                return r

            box = ToolBox(crm, emit, transcript_wait_s=0.2)
            await fill(box, f"Koval{tag}", f"a.{tag}@example.com", "+1 202 555 0143")
            r = await box.call("save_contact")
            check("no save without confirmation", r.get("error") == "not_confirmed", r)
            await box.call("set_field", {"field": "last_name", "value": f"Kovalenko{tag}"})
            await confirm(box)
            r = await box.call("save_contact")
            check("saved and verified", r.get("status") == "saved_and_verified", r)
            check(
                "corrected name stored",
                r.get("record", {}).get("name") == f"Anna Kovalenko{tag}",
                r,
            )
            r = await box.call("save_contact")
            check("second save is a no-op", r.get("status") == "already_saved", r)

            await fill(box, f"Kovalenko{tag}", f"a.{tag}@example.com")
            await confirm(box)
            r = await box.call("save_contact")
            check("duplicate reported", r.get("error") == "duplicate", r)
            print("     existing:", r.get("existing"))
            r = await box.call("save_contact")
            check("duplicate needs a new yes", r.get("error") == "not_confirmed", r)
            r = await confirm(box)
            check("duplicate warning", "warning" in r, r)
            r = await box.call("save_contact")
            check("accepted duplicate saved", r.get("status") == "saved_and_verified", r)

            await fill(box, f"Phone{tag}", "")
            # The agent refuses such a number itself, so it is typed past the agent.
            await crm.set_field("phone", "+15550143")
            await confirm(box)
            r = await box.call("save_contact")
            check("CRM rejection reported", r.get("error") == "rejected", r)
            r = await box.call("set_field", {"field": "phone", "value": "+12025550143"})
            await confirm(box)
            r = await box.call("save_contact")
            check("saved after fixing the phone", r.get("status") == "saved_and_verified", r)

            await fill(box, f"O'Brien-Їжак{tag}", "")
            await confirm(box)
            r = await box.call("save_contact")
            check("apostrophe and Cyrillic", r.get("status") == "saved_and_verified", r)

            await fill(box, f"Gone{tag}", "")
            r = await box.call("cancel")
            check("cancel", r["ok"], r)
            await fill(box, f"Next{tag}", "")
            r = await box.call("read_form")
            check(
                "clean form after cancel",
                r["values"]["email"] == "" and r["values"]["last_name"] == f"Next{tag}",
                r,
            )
            await box.call("cancel")

            r = await box.call("find_contact", {"query": f"Anna O'Brien-Їжак{tag}"})
            check("found by the full name", r.get("exact") and len(r["found"]) == 1, r)
            r = await box.call("edit_contact")
            check("opened for changes", r["ok"], r)
            for f, v in (("city", "Львів"), ("phone", "+12025550177"), ("note", "One\ntwo")):
                await box.call("set_field", {"field": f, "value": v})
            r = await confirm(box)
            check(
                "only the changes are read back", set(r["changes"]) == {"city", "phone", "note"}, r
            )
            r = await box.call("save_contact")
            check("changes saved", r.get("status") == "saved_and_verified", r)
            await box.call("edit_contact")
            await box.call("set_field", {"field": "city", "value": "Київ"})
            r = await box.call("cancel")
            check("change dropped", r["ok"], r)
            r = await box.call("find_contact", {"query": f"Qwxz{tag}"})
            check("nobody found", r["ok"], r)

            r = await box.call("find_contact", {"query": f"O'Brien-Їжак{tag}"})
            for days, clock in ((9, "15:30"), (12, "")):
                day = (date.today() + timedelta(days=days)).isoformat()
                what = {"text": f"Call back, {tag}", "date": day, "time": clock}
                r = await box.call("set_reminder", what)
                check("a day nobody named is refused", r.get("error") == "not_heard", r)
                box.user_said("Remind me in two weeks")
                r = await box.call("set_reminder", what)
                check("reminder filled", r["ok"], r)
                r = await box.call("save_contact")
                check("no reminder without a yes", r.get("error") == "not_confirmed", r)
                await confirm(box)
                r = await box.call("save_contact")
                check(f"reminder saved, time {clock or 'not set'}", r["ok"], r)
            box.user_said("One more in two weeks")
            r = await box.call("set_reminder", {"text": tag, "date": day})
            check("one more reminder filled", r["ok"], r)
            r = await box.call("cancel")
            check("reminder dropped", r["ok"], r)
            r = await box.call("edit_contact")
            check("the city was not changed", r["ok"] and r["values"]["city"] == "Львів", r)
        finally:
            # Remove only what this run has created: the tag is unique.
            auth = ("admin", os.environ.get("ESPO_PASSWORD", "local-dev-only"))
            async with httpx.AsyncClient(auth=auth, base_url=URL + "api/v1/") as api:
                query = {
                    "where[0][type]": "contains",
                    "where[0][attribute]": "lastName",
                    "where[0][value]": tag,
                }
                for contact in (await api.get("Contact", params=query)).json()["list"]:
                    await api.delete(f"Contact/{contact['id']}")
                query["where[0][attribute]"] = "name"
                for task in (await api.get("Task", params=query)).json()["list"]:
                    await api.delete(f"Task/{task['id']}")
            await crm.close()
            await browser.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
