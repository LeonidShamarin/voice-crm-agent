# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""The agent's tools and the rules that guard them.

The model can only call what is listed here. Saving needs three things that the model
cannot fake: a read-back of the current form version, a clear yes from the user that came
after it, and a form that still shows the same values.
"""

import asyncio
import difflib
import re
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from enum import StrEnum
from typing import Any

from phonenumbers import COUNTRY_CODE_TO_REGION_CODE

from .contacts import BadValue, phone_in_groups, similar_domain
from .crm.base import (
    EXTRA_FIELDS,
    FIELDS,
    MAIN_FIELDS,
    REMINDER_FIELDS,
    CrmDriver,
    CrmError,
    Found,
    NoSuchCompany,
    Values,
)
from .reminders import (
    BadTime,
    clean_when,
    date_was_said,
    hour_is_clear,
    in_words,
    other_day,
    when_words,
)
from .rules import (
    affirms,
    claims_saved,
    clean_value,
    ending_was_said,
    has_digits,
    has_objection,
    is_against,
    is_confirmation,
    letters,
    same_value,
    spelled,
)

QUIET_S = 1.2  # after a yes the user must be silent for this long
TRANSCRIPT_LAG_S = 2.5  # words of a finished phrase come this late at most
MAX_HOLD_S = 8
CREATE_WORDS = "create add make new company it the a створи створіть додай додайте нову компанію її"
MAX_SPELLED_AGAIN = 3  # the recognition may lose a letter every time

Emit = Callable[..., Awaitable[None]]

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "open_contact_form",
        "description": "Open an empty form for another NEW contact. For the first contact it is "
        "not needed: set_field opens the form. To change a stored contact use edit_contact.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "find_contact",
        "description": (
            "Search the CRM for stored contacts by a name, an email or a phone number. Returns "
            "numbered results. Changes nothing."
        ),
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "edit_contact",
        "description": (
            "Open a stored contact to change it with set_field. number is from find_contact. "
            "Without a number it is the contact that was just saved or opened."
        ),
        "parameters": {"type": "object", "properties": {"number": {"type": "integer"}}},
    },
    {
        "name": "set_reminder",
        "description": (
            "Fill in a reminder about a stored contact: what to do and when. Call it again with all "
            "values to correct it. It is not saved yet: request_confirmation and save_contact "
            "follow, as for a contact. number is from find_contact, without it the reminder is "
            "about the contact that was just saved or opened."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "What to do, in the user's words"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "time": {"type": "string", "description": "HH:MM, 24 hours, or empty"},
                "number": {"type": "integer"},
            },
            "required": ["text", "date"],
        },
    },
    {
        "name": "set_field",
        "description": (
            "Type one value into the form, or replace it. An empty value clears the field. "
            "Returns what the form really contains now. note is free text about the contact, for "
            "example: asked to call back on Tuesday. A note replaces the old one."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "field": {"type": "string", "enum": list(FIELDS)},
                "value": {"type": "string"},
            },
            "required": ["field", "value"],
        },
    },
    {
        "name": "read_form",
        "description": "Read all fields from the screen.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "request_confirmation",
        "description": (
            "Call it when the data is complete, right before asking the user to confirm. "
            "Returns the exact values to read back."
        ),
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "save_contact",
        "description": (
            "Save what is in the open form: a new contact, the changes of a stored one, or a "
            "reminder. Works only after request_confirmation and a clear yes from the user. It "
            "also opens the stored record and checks it."
        ),
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "cancel",
        "description": "Discard the unsaved form.",
        "parameters": {"type": "object", "properties": {}},
    },
]
TOOL_NAMES = {t["name"] for t in TOOL_SPECS}
SIMILAR = 0.6  # a misheard name is still found when this part of it is right
_ABOUT_CONTACT = re.compile(r"\bcontact\b|(?<!\w)контакт", re.IGNORECASE)
_ABOUT_REMINDER = re.compile(r"\b(?:reminder|task)\b|(?<!\w)(?:нагадуван|завдан)", re.IGNORECASE)


class Status(StrEnum):
    IDLE = "idle"
    EDITING = "editing"
    CONFIRMING = "confirming"
    SAVING = "saving"
    SAVED = "saved"
    UNKNOWN = "unknown"


class Kind(StrEnum):
    """What is in the open form."""

    NEW = "new"
    EDIT = "edit"
    REMINDER = "reminder"


class ToolBox:
    def __init__(
        self,
        crm: CrmDriver,
        emit: Emit,
        max_calls: int = 80,
        transcript_wait_s: float = 1.5,
        transcript_settle_s: float = 0.4,
        country_code: str = "",
        now: Callable[[], datetime] = datetime.now,
    ):
        self.crm = crm
        self.emit = emit
        self.max_calls = max_calls
        self.transcript_wait_s = transcript_wait_s
        self.transcript_settle_s = transcript_settle_s
        self.country_code = country_code
        self.now = now  # the user's own clock
        self.kind = Kind.NEW
        self.current: Found | None = None  # the contact that was just saved or opened
        self._found: list[Found] = []  # the numbered results of the last search
        self._searched = False  # the talk is about stored contacts, not about a new one
        self._reminded = False  # a reminder was saved in this session
        self._unsure: Values = {}  # a reminder that may or may not be saved
        self._was: Values = {}  # a stored contact before the changes
        self.closing = False
        self._saved_names: tuple[str, ...] = ()
        self._utterance_at = 0.0
        self.status = Status.IDLE
        self.values: Values = dict.fromkeys(FIELDS, "")
        self.version = 0
        self.record_id: str | None = None
        self.calls = 0
        self.log: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()
        self._running: set[asyncio.Task] = set()
        self._asked_version: int | None = None  # version read back to the user
        self._snapshot: Values = {}
        self._question_heard = False  # the agent has spoken since request_confirmation
        self._agent_said = ""  # what the agent has said since request_confirmation
        self._objected = False
        self._button_yes = False
        self._duplicate_version: int | None = None
        self._utterance = ""
        self._utterance_open = False
        self._heard = ""
        self._heard_before = ""  # before the last save: "add Anna, and remind me on Friday"
        self._utterances = 0
        self._words = 0  # pieces of the user's speech so far
        self._doubts: dict[tuple[str, str], int] = {}  # what the user was asked about, and when
        self._refused_phone: tuple[str, int] | None = None
        self._more_digits = False
        self._email_piece = ""  # the last incomplete email
        self._email_grows = False
        self._failures: dict[str, int] = {}
        self._company_asked = ("", 0)
        self._spelled_again = 0
        self._since_refusal = ""
        self._noisy = False  # a yes was heard, but the microphone never went quiet
        # Has the user said something that is still on its way here? Set by a voice provider.
        self.unread: Callable[[], bool] = lambda: False
        self.voice_at = float("-inf")  # when the microphone last heard speech

    # --- what the conversation layer reports ------------------------------------------

    def user_said(self, text: str) -> None:
        """Streaming transcript of the user, or a typed message."""
        text = re.sub(r"<[^<>]*>", "", text)  # marks like <noise> are not words
        if not re.search(r"\w", text):
            if self._utterance_open:
                self._utterance += text
            return
        if not self._utterance_open:
            if self._question_heard and is_against(self._utterance, self._shown()):
                self._objected = True  # this new "okay" needs a new read-back
            self._utterance, self._utterance_open = "", True
            self._utterances += 1
            text = " " + text
        self._utterance += text
        self._words += 1
        self._utterance_at = time.monotonic()
        self._since_refusal = (self._since_refusal + text)[-1000:]
        if has_objection(self._utterance, self._shown(), strict=True):
            self._button_yes = False  # "no, wait" after the button takes the yes back
        self._heard = (self._heard + text)[-4000:]

    @property
    def user_started(self) -> bool:
        """Has the user spoken or typed yet? The sound comes earlier than its transcript."""
        return self._utterances > 0 or self.voice_at > float("-inf")

    def agent_spoke(self, text: str = "?") -> None:
        self._utterance_open = False
        self._agent_said = (self._agent_said + text)[-2000:]
        if self._asked_version is not None and not self._question_heard:
            self._question_heard = True
            self._utterance = ""  # whatever was said before the question is not an answer

    def _shown(self) -> str:
        if self.kind is Kind.REMINDER and self.values["date"]:
            v = self.values
            when = when_words(v["date"], v["time"], self.now().date())
            return f"{v['contact']} {v['task']} {when}"
        return " ".join(self.values.values())

    def _agrees(self) -> bool:
        """Is the last thing the user said after the read-back a clear yes?"""
        return (
            self._question_heard
            and not self._objected
            and self._was_read_back()
            and is_confirmation(self._utterance, self._shown())
        )

    def _was_read_back(self) -> bool:
        """ "One moment" is not a read-back: the name or a question must have been said."""
        said = re.sub(r"(?i)апостроф|дефіс|apostrophe|hyphen|dash", "", self._agent_said)
        about = self.values["task" if self.kind is Kind.REMINDER else "last_name"]
        return "?" in said or letters(about) in letters(said)

    def button_confirm(self, version: object) -> bool:
        """The Confirm button is an explicit yes for the version the user saw on the page."""
        if self.status is not Status.CONFIRMING or self._asked_version != self.version:
            return False
        if version != self.version:
            return False
        self._button_yes = True
        return True

    def withdraw(self) -> None:
        """The user is against saving: any earlier yes is void."""
        self._button_yes = False
        self._objected = True
        self._utterance, self._utterance_open = "", False

    def false_claim(self, agent_text: str) -> bool:
        found = tuple(x.name.split()[-1] for x in self._found if x.name)
        return any(
            self._false(x, self._saved_names + found)
            for x in re.split(r"(?<=[.!?])\s+", agent_text)
        )

    def _false(self, sentence: str, names: tuple[str, ...]) -> bool:
        unsaved_reminder = self.kind is Kind.REMINDER and not self.record_id
        if _ABOUT_REMINDER.search(sentence):
            open_now = unsaved_reminder and self.status is not Status.IDLE
            return (open_now or not self._reminded) and claims_saved(sentence)
        if self.record_id:
            return False  # a record does exist, so speaking about it is not a lie
        if unsaved_reminder and _ABOUT_CONTACT.search(sentence):
            return False  # the contact itself is stored
        if self.kind is Kind.EDIT and self.status is not Status.IDLE:
            names = ()
        return claims_saved(sentence, names)

    def summary(self) -> str:
        filled = ", ".join(f"{k}={v!r}" for k, v in self.values.items() if v) or "empty"
        form = {Kind.EDIT: "changes of a stored contact", Kind.REMINDER: "a reminder"}
        about = f"; contact at hand: {self.current.name!r}" if self.current else ""
        return (
            f"form: {form.get(self.kind, 'a new contact')}; form status: {self.status.value}; "
            f"values: {filled}{about}"
        )

    async def close(self) -> None:
        """No new save may start. One that has already started is waited for."""
        self.closing = True
        await self.settle()

    async def settle(self) -> None:
        """Wait until no action is running."""
        async with self._lock:
            pass

    # --- tool calls -------------------------------------------------------------------

    async def call(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run one tool. Always returns a dict the model can read, never raises CrmError.

        A started action is finished even if the caller is cancelled by an interruption or the
        end of the session: a half-pressed Save is the worst outcome.
        """
        task = asyncio.create_task(self._call(name, args))
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        return await asyncio.shield(task)

    async def _call(self, name: str, args: dict[str, Any] | None) -> dict[str, Any]:
        args = args or {}
        async with self._lock:
            started = time.monotonic()
            self.calls += 1
            if self.calls > self.max_calls:
                result = _fail("limit", "The action limit of this session is reached.")
            elif name not in TOOL_NAMES:
                result = _fail("unknown_tool", f"There is no tool called {name[:40]}.")
            else:
                try:
                    result = await getattr(self, "_" + name)(**self._args(name, args))
                except ValueError as e:
                    result = _fail("invalid", str(e), **getattr(e, "details", {}))
                except CrmError as e:
                    result = _fail("crm_error", str(e))
            entry = {
                "name": name,
                "args": args,
                "result": result,
                "ms": round((time.monotonic() - started) * 1000),
            }
            self.log.append(entry)
            await self.emit("tool", **entry)
            await self.emit_state()
            return result

    async def emit_state(self) -> None:
        await self.emit(
            "state",
            status=self.status.value,
            values=self.values,
            record_id=self.record_id,
            version=self.version,
            form=self.kind.value,
            was=self._was if self.kind is Kind.EDIT else {},
        )

    @staticmethod
    def _args(name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "find_contact":
            query = " ".join(str(args.get("query") or "").split())
            if not 2 <= len(query) <= 100:
                raise ValueError("query must be a name, an email or a phone number")
            return {"query": query}
        if name in ("edit_contact", "set_reminder"):
            number = args.get("number")
            if number is not None and not re.fullmatch(r"\d{1,2}(\.0)?", str(number)):
                raise ValueError("number must be a number from the search results")
            chosen = {"number": int(float(number)) if number is not None else 0}
            if name == "edit_contact":
                return chosen
            texts = {k: " ".join(str(args.get(k) or "").split()) for k in ("text", "date", "time")}
            return chosen | texts
        if name != "set_field":
            return {}
        field, value = args.get("field"), args.get("value")
        if field not in FIELDS:
            raise ValueError(f"field must be one of: {', '.join(FIELDS)}")
        if not isinstance(value, str | int):
            raise ValueError("value must be text")
        return {"field": field, "value": str(value)}

    def _changed(self) -> None:
        """Any change makes an earlier yes worthless."""
        self.version += 1
        self._asked_version = None
        self._question_heard = False
        self._button_yes = False
        self._objected = False
        self._agent_said = ""

    async def _open_contact_form(self) -> dict[str, Any]:
        if busy := self._other_form(Kind.NEW):
            return busy
        if self.status in (Status.EDITING, Status.CONFIRMING):
            try:
                self.values = await self.crm.read_form()
                return {"ok": True, "note": "The form is already open.", "values": self.values}
            except CrmError:
                pass  # the page has lost the form, open a new one
        saved, unknown = self._saved_now(), self.status is Status.UNKNOWN
        await self._new_form()
        result = {"ok": True, "values": self.values}
        if saved:
            result["note"] = (
                f"{saved} IS already saved and stays in the CRM. This is a new, second contact. If "
                "the user wanted to correct the saved one, call cancel, then find_contact and "
                "edit_contact."
            )
        if unknown:
            result["note"] = (
                "The result of the previous save is unknown: that contact may already be in the "
                "CRM. Tell the user so and do not enter the same contact again."
            )
        return result

    def _saved_now(self) -> str:
        if self.status is not Status.SAVED or self.kind is not Kind.NEW:
            return ""
        return " ".join(x for x in (self.values["first_name"], self.values["last_name"]) if x)

    def _forget(self) -> None:
        """What was said about the previous contact proves nothing about the next one."""
        self._heard_before, self._heard = self._heard, ""
        self._since_refusal = ""
        self._doubts.clear()
        self._spelled_again = 0
        self._refused_phone = None
        self._failures.clear()

    def _other_form(self, kind: Kind) -> dict[str, Any] | None:
        """Unsaved data of one form must not be lost by opening another."""
        if self.status not in (Status.EDITING, Status.CONFIRMING) or self.kind is kind:
            return None
        return _fail(
            "form_open",
            f"There is an unsaved form: {self.summary()}. Ask the user: save it first, or drop it? "
            "For dropping call cancel.",
        )

    async def _new_form(self) -> None:
        await self.crm.open_form()
        self._start(Kind.NEW, dict.fromkeys(FIELDS, ""))
        self.current = None
        self._found, self._searched = [], False

    def _start(self, kind: Kind, values: Values) -> None:
        if self.record_id and self.kind is not Kind.REMINDER:
            self._saved_names += (self.values["last_name"],)
        self.kind, self.values = kind, values
        self._was = {}
        self.record_id = None
        self._duplicate_version = None
        self._failures.clear()
        self._changed()
        self.status = Status.EDITING

    async def _find_contact(self, query: str) -> dict[str, Any]:
        if self.status in (Status.EDITING, Status.CONFIRMING):
            return self._other_form(Kind.REMINDER if self.kind is Kind.NEW else Kind.NEW)
        # From here on nobody is chosen: a failed search must not lead to the previous person.
        self._found, self.current, self._searched = [], None, True
        found, similar = await self._search(query)
        self._found = found
        if not found:
            return {
                "ok": True,
                "found": [],
                "next": "Nothing was found, say so. Ask to repeat or spell the name, or for the "
                "email or phone. A name may also be stored in the other alphabet: Коваль, Koval.",
            }
        rows = [
            {"number": i, "name": x.name, "email": x.email, "phone": x.phone}
            for i, x in enumerate(found, 1)
        ]
        if similar:
            what = "There is no exact match, these are only similar. Ask if one of them is meant."
        elif len(found) > 1:
            what = (
                "Several contacts match. Ask which one, by what differs. Do not read all details. "
                "If the right one is not here, ask for the email or phone."
            )
        else:
            what = "To change it call edit_contact, for a reminder call set_reminder."
        return {"ok": True, "found": rows, "exact": not similar, "next": what}

    async def _search(self, query: str) -> tuple[list[Found], bool]:
        """The contacts, and whether they are only similar to what was asked for."""
        if not re.search(r"[^\W\d_]", query):  # a phone number
            try:
                query = clean_value("phone", query, self.country_code)
            except ValueError:
                query = re.sub(r"[^\d+]", "", query)
            return await self.crm.find(query), False
        found = await self.crm.find(query)
        if "@" in query:
            return found, False
        words = query.split()
        # The recognition often gets the end of a surname wrong, so its beginning is tried, too.
        parts = dict.fromkeys((words[-1], words[0], words[-1][:3], words[0][:3]))
        for part in [] if found else parts:
            if found := [x for x in await self.crm.find(part) if _alike(query, x.name)]:
                break
        # "Koval" also finds Kovalenko, but only Koval is what was asked for.
        exact = [x for x in found if set(_name(query)) <= set(_name(x.name))]
        return exact or sorted(found, key=lambda x: -_likeness(query, x.name)), not exact

    def _chosen(self, number: int) -> Found | dict[str, Any]:
        """The contact the model means, or a refusal."""
        if number:
            if number <= len(self._found):
                return self._found[number - 1]
            return _fail(
                "no_such_number",
                "There is no such result. For the contact at hand call it without a number, for "
                "another one call find_contact first.",
            )
        if self.current:
            return self.current
        if len(self._found) == 1:
            return self._found[0]
        if self._found:
            return _fail("which_contact", "Several contacts were found. Ask which one is meant.")
        return _fail(
            "which_contact", "No contact is chosen. Ask whose contact it is and call find_contact."
        )

    async def _edit_contact(self, number: int) -> dict[str, Any]:
        if busy := self._other_form(Kind.EDIT):
            return busy
        contact = self._chosen(number)
        if isinstance(contact, dict):
            return contact
        if self.status in (Status.EDITING, Status.CONFIRMING):
            if self.current and contact.record_id == self.current.record_id:
                return {"ok": True, "note": "It is already open.", "values": self.values}
            return self._other_form(Kind.NEW)
        values = await self.crm.open_record(contact.record_id)
        self._start(Kind.EDIT, values)
        self._was = dict(values)
        self.current = contact
        return {
            "ok": True,
            "values": {k: v for k, v in values.items() if v},
            "next": "Call set_field for every change the user has already named. If they have not "
            "named any, ask what to change. Do not read all the values aloud.",
        }

    async def _set_reminder(self, number: int, text: str, date: str, time: str) -> dict[str, Any]:
        if busy := self._other_form(Kind.REMINDER):
            return busy
        contact = self._chosen(number)
        if isinstance(contact, dict):
            return contact
        text = clean_value("note", text)[:200]
        if not text:
            return _fail("missing", "Ask what to remind about.")
        try:
            day, clock = clean_when(date, time, self.now())
        except BadTime as e:
            self._reminder_refused()
            return _fail("invalid", str(e), **e.details)
        wanted = {"contact": contact.name, "task": text, "date": day, "time": clock}
        unsure = self.status is Status.UNKNOWN and self.kind is Kind.REMINDER
        if unsure and all(same_value(k, v, self._unsure.get(k, "")) for k, v in wanted.items()):
            return _fail(
                "unknown_outcome",
                "This very reminder may already be in the CRM. Do not repeat it, tell the user.",
            )
        if refusal := await self._date_doubt(day, clock):
            self._reminder_refused()
            return refusal
        is_open = self.status in (Status.EDITING, Status.CONFIRMING)
        if not is_open or self.current is None or contact.record_id != self.current.record_id:
            await self.crm.open_reminder(contact.record_id)
            self._start(Kind.REMINDER, dict.fromkeys(REMINDER_FIELDS, ""))
            self.current = contact
        self._changed()
        self.status = Status.EDITING
        self.values = await self.crm.fill_reminder(wanted)
        wrong = [k for k in REMINDER_FIELDS[1:] if not same_value(k, wanted[k], self.values[k])]
        if not set(_name(contact.name)) <= set(
            _name(self.values["contact"])
        ):  # a middle name is ok
            wrong.append("contact")
        if wrong:
            return _fail("mismatch", "The form shows other values.", fields=wrong, form=self.values)
        return {
            "ok": True,
            "form_shows": {**self.values, "date": in_words(day)},
            "next": "Call request_confirmation now. It is not saved yet.",
        }

    def _reminder_refused(self) -> None:
        """The user wanted other values, so an earlier yes must not save the old ones."""
        if self.status in (Status.EDITING, Status.CONFIRMING):
            self._changed()
            self.status = Status.EDITING

    async def _date_doubt(self, day: str, clock: str) -> dict[str, Any] | None:
        """The model must not invent a date or be a day wrong."""
        is_open = self.status in (Status.EDITING, Status.CONFIRMING)
        if is_open and self.kind is Kind.REMINDER and self.values["date"] == day:
            heard = ""  # the day was accepted already, only something else has changed
        else:
            deadline = time.monotonic() + self.transcript_wait_s
            while self._heard and not date_was_said(self._heard) and time.monotonic() < deadline:
                await asyncio.sleep(0.05)
            # The latest words about a day count: "no, on the 20th" wins over an earlier "Friday".
            all_heard = (self._utterance, self._heard, self._heard_before)
            heard = next((x for x in all_heard if date_was_said(x)), "")
            if not heard and any(all_heard) and not self._confirmed("date", day):
                return _fail("not_heard", "The user did not name a day. Ask when to remind.")
        meant = other_day(day, heard, self.now().date())
        if meant and not self._confirmed("date", day):
            return _fail(
                "check_date",
                f"{day} is {in_words(day)}, but the user named {in_words(meant)}. If you have "
                f"miscounted, call set_reminder with date {meant} now. If the user means some "
                "other day, ask which one.",
                problem="reminder_day",
                expected=in_words(meant),
            )
        said = f"{self._heard_before} {self._heard}"
        if clock and not hour_is_clear(clock, said) and not self._confirmed("hour", clock):
            return _fail(
                "check_time",
                f"{clock} is an unusual hour. Ask if morning or evening is meant, then call "
                "set_reminder again.",
                problem="reminder_hour",
            )
        return None

    async def _set_field(self, field: str, value: str) -> dict[str, Any]:
        if self.status is Status.UNKNOWN:
            return _fail("unknown_outcome", "The last save has an unknown result. Tell the user.")
        if self.status is Status.SAVED:
            return _fail(
                "already_saved",
                "It is already saved. If the user is correcting the saved contact, call "
                "edit_contact first, then set_field. For another new contact call open_contact_form.",
            )
        if busy := self._other_form(Kind.EDIT if self.kind is Kind.EDIT else Kind.NEW):
            return busy
        if self.status is Status.IDLE and (self._searched or self.current):
            return _fail(
                "no_open_form",
                "No contact is open. To change a stored one call edit_contact first. For a new "
                "contact call open_contact_form first. Then set_field.",
            )
        value, refusal = await self._check(field, value)
        if refusal:
            return self._refuse(field, refusal)
        self._failures.pop(field, None)
        if field == "phone":
            self._refused_phone = None
        if self.status is Status.IDLE:
            await self._new_form()
        old = self.values[field]
        same = bool(value) and same_value(field, value, old)
        self._changed()
        self.status = Status.EDITING
        try:
            actual = await self.crm.set_field(field, value)
        except NoSuchCompany as e:
            if not self._may_create(value):
                self.values = {**self.values, field: ""}
                self._company_asked = (value.lower(), self._utterances)
                return _fail(
                    "no_such_company",
                    f"{value} is not in the CRM and was not filled in. Ask the user: create the "
                    "company, or go on without it? After a clear yes call set_field with it again. "
                    "If one of the similar names was meant, call set_field with that name.",
                    similar=e.close,
                )
            actual = await self.crm.create_company(value)
        self.values = {**self.values, field: actual.strip()}
        if not same_value(field, value, actual):
            return _fail("mismatch", f"The form shows {actual!r} instead of {value!r}.")
        result = {"ok": True, "field": field, "form_shows": actual}
        if same:
            result["unchanged"] = (
                "The form already had exactly this value, nothing was corrected. If the user said "
                "it was wrong, say that you hear the same again, and offer to spell it letter by "
                "letter or to type it in the text box."
            )
        if self.kind is Kind.EDIT:
            if old and not same:
                result["was"] = old
                if field == "note":
                    result["note"] = (
                        "The old note was replaced. If the user wanted to add to it, call set_field "
                        "with the old text and the new one together."
                    )
            result["next"] = "When the user has named every change, call request_confirmation."
        elif empty := [f for f in MAIN_FIELDS if not self.values[f]]:
            result["still_empty"] = empty
            result["next"] = (
                "Set the ones the user has already given. If the user has declined the rest or "
                "said that is all, do not ask about them: call request_confirmation now."
            )
        return result

    def _may_create(self, company: str) -> bool:
        """A company is created only after a yes to the question about this very name."""
        name, asked = self._company_asked
        return (
            name == company.lower()
            and self._utterances > asked
            and affirms(self._utterance.lower())
            and not has_objection(self._utterance, f"{self._shown()} {company} {CREATE_WORDS}")
        )

    async def _check(self, field: str, value: str) -> tuple[str, dict[str, Any] | None]:
        """The clean value, or a refusal that says what is wrong with it."""
        if field == "email":  # piece by piece, like a phone number: that is no failure
            old, self._email_piece = self._email_piece, value.lower().strip()
            self._email_grows = (
                bool(old) and self._email_piece != old and value.lower().startswith(old)
            )
        if field == "phone" and value and not await self._new_words(value):
            return value, _fail(
                "not_heard",
                "The user has not said a new number yet. Never complete a number yourself: say "
                "which digits you have and ask what comes next.",
            )
        try:
            value = clean_value(field, value, self.country_code)
        except BadValue as e:
            if not (e.possible and self._confirmed(e.details["problem"], e.possible)):
                extra = {}
                if field == "phone":
                    digits = re.sub(r"\D", "", value)
                    old = self._refused_phone[0] if self._refused_phone else ""
                    self._more_digits = bool(old) and digits != old and digits.startswith(old)
                    self._refused_phone = (digits, self._words)
                    self._since_refusal = ""
                    extra["digits_so_far"] = digits
                if e.possible:
                    extra["next"] = (
                        "If the user says that the number is right, call set_field with it again."
                    )
                return value, _fail("invalid", str(e), **e.details, **extra)
            value = e.possible
        except ValueError as e:
            return value, _fail("invalid", str(e))
        if field.endswith("_name") and (refusal := self._misspelled(field, value)):
            return value, refusal
        if field != "email" or not value:
            return value, None
        if self._invented_domain(value):
            return value, _fail(
                "not_heard",
                f"{value.rsplit('@', 1)[-1]} was not heard clearly. If parts were joined or dropped, "
                f"ask for the missing part. If you are sure, ask: is it {value}, yes or no? After "
                f"a yes call set_field with it again.",
                problem="email_ending",
            )
        if not await self._heard_ending(value):
            return value, _fail(
                "not_heard",
                f"The user did not say the ending of {value}. Do not guess: ask for the full "
                "address, and call set_field again after the answer.",
                problem="email_ending",
            )
        domain, meant = value.rsplit("@", 1)[-1], similar_domain(value)
        # "Yes, gmail.com" is a yes to the suggestion, not to the typo.
        chosen = meant.split(".")[0]
        corrected = chosen in self._utterance.lower() and chosen not in domain
        if meant and (corrected or not self._confirmed("domain", domain)):
            return value, _fail(
                "check_domain",
                f"{domain} looks like a mistake: ask whether {meant} was meant. If it was, call "
                f"set_field with {meant}. If the user insists on {domain}, call set_field again.",
                problem="email_domain_typo",
                expected=meant,
            )
        return value, None

    def _misspelled(self, field: str, value: str) -> dict[str, Any] | None:
        """Kowalski in the form, but the user has spelled K O W A L S K Y."""
        other = "first_name" if field == "last_name" else "last_name"
        word = spelled(self._heard, value, self.values[other])
        if not word:
            return None
        doubt = (field, word + "/" + value)
        asked = self._doubts.setdefault(doubt, self._utterances)
        if self._utterances > asked:
            again = spelled(self._utterance, value, self.values[other]) == word
            self._spelled_again += again
            if not again or self._spelled_again > MAX_SPELLED_AGAIN:
                return None  # asked about it already, and the user has answered
            self._doubts[doubt] = self._utterances
        return _fail(
            "check_spelling",
            f"The user spelled {word}, but this is {value}. If the letters were for this field, "
            f"call set_field with {word}. If you are not sure, ask which one is right.",
            problem="spelling",
            expected=word,
        )

    def _invented_domain(self, email: str) -> bool:
        """After a refused email the model may glue the parts: harrison + example."""
        name = email.rsplit("@", 1)[-1].split(".")[0]
        if not self._failures.get("email") or re.search("[а-яіїєґ]", self._heard.lower()):
            return False
        heard = re.sub(r"\b(?:dash|hyphen|minus|underscore)\b", "", self._heard.lower())
        heard = re.sub(r"[^a-z0-9]", "", heard)
        said = re.sub(r"[^a-z0-9]", "", name) in heard
        return bool(heard) and not said and not self._confirmed("email", email)

    def _refuse(self, field: str, refusal: dict[str, Any]) -> dict[str, Any]:
        """The user wanted another value, so an earlier yes must not save the old one."""
        if self.status in (Status.EDITING, Status.CONFIRMING):
            self._changed()
            self.status = Status.EDITING
        if old := self.values[field]:
            refusal["form_still_shows"] = old
        if field == "phone" and self._more_digits:
            self._more_digits = False  # the number is growing piece by piece, that is no failure
            return refusal
        if field == "email" and self._email_grows:
            return refusal
        self._failures[field] = self._failures.get(field, 0) + 1
        if self._failures[field] >= 2:
            refusal["offer_typing"] = (
                "This has failed more than once. Say that the user can also type the value in the "
                "text box on the page, or leave this field empty. You cannot type for them."
            )
        return refusal

    async def _new_words(self, phone: str) -> bool:
        """After a refused number a different one needs new words from the user."""
        if not self._refused_phone or not self._heard:
            return True
        old, words = self._refused_phone
        new = re.sub(r"\D", "", phone)
        if self._same_number(old, new):
            return True
        shorter = old.startswith(new)  # "remove the last digit" has no digits in it
        deadline = time.monotonic() + self.transcript_wait_s
        while time.monotonic() < deadline:
            if self._words != words and (shorter or has_digits(self._since_refusal)):
                return True
            await asyncio.sleep(0.05)
        return self._words != words and (shorter or has_digits(self._since_refusal))

    @staticmethod
    def _same_number(old: str, new: str) -> bool:
        """The same digits, perhaps with a country code. An area code would be an invention."""
        old, new = old.lstrip("0"), new.lstrip("0")
        code = new[: len(new) - len(old)] if old and new.endswith(old) else "-"
        return not code or (code.isdigit() and int(code) in COUNTRY_CODE_TO_REGION_CODE)

    def _answered(self, reason: str, value: str) -> bool:
        """Was the user asked about this very value, and have they answered since?"""
        if self._utterances <= self._doubts.get((reason, value), self._utterances):
            return False
        said = self._utterance.lower()
        if reason == "domain":  # "no, it is gmial" or "yes"
            return affirms(said) or value.split(".")[0] in said
        return affirms(said) or (reason == "phone_code" and has_digits(said))

    def _confirmed(self, reason: str, value: str) -> bool:
        if self._answered(reason, value):
            return True
        self._doubts[reason, value] = self._utterances
        return False

    async def _heard_ending(self, email: str) -> bool:
        deadline = time.monotonic() + self.transcript_wait_s
        while self._heard or time.monotonic() < deadline:
            if ending_was_said(email, self._heard):
                return True
            if self._answered("ending", email):
                return True
            if time.monotonic() >= deadline:
                self._doubts["ending", email] = self._utterances
                return False
            await asyncio.sleep(0.05)
        return True  # there is no transcript at all, nothing to compare with

    async def _shown_form(self) -> Values:
        if self.kind is Kind.REMINDER:
            return await self.crm.read_reminder_form()
        return await self.crm.read_form()

    def _changes(self) -> dict[str, dict[str, str]]:
        """What the user is about to change in a stored contact."""
        return {
            f: {"was": self._was[f], "will_be": v}
            for f, v in self.values.items()
            if not same_value(f, v, self._was[f])
        }

    async def _read_form(self) -> dict[str, Any]:
        if self.status in (Status.EDITING, Status.CONFIRMING):
            self.values = await self._shown_form()
        return {"ok": True, "status": self.status.value, "values": self.values}

    async def _request_confirmation(self) -> dict[str, Any]:
        if self.status not in (Status.EDITING, Status.CONFIRMING):
            return _fail("nothing_to_confirm", f"The form status is {self.status.value}.")
        self.values = await self._shown_form()
        changes = self._changes() if self.kind is Kind.EDIT else {}
        if self.kind is Kind.EDIT and not changes:
            return _fail("nothing_changed", "Nothing is changed yet. Ask what to change.")
        if self.kind is not Kind.REMINDER:
            if not self.values["last_name"]:
                return _fail("missing", "Last name is required. Ask the user for it.")
            if (self.kind is Kind.NEW or "last_name" in changes) and (
                refusal := self._misspelled("last_name", self.values["last_name"])
            ):
                return refusal
        self._asked_version = self.version
        self._snapshot = dict(self.values)
        self._question_heard = False
        self._agent_said = ""
        self._objected = False
        self._button_yes = False
        self.status = Status.CONFIRMING
        result = {"ok": True, **self._read_back(changes)}
        if self._duplicate_version == self.version:
            result["warning"] = "A similar contact already exists. Ask if a second one is needed."
        return result

    def _read_back(self, changes: dict[str, dict[str, str]]) -> dict[str, Any]:
        """What the agent has to say aloud, and how."""
        if self.kind is Kind.REMINDER:
            when = {
                "date": in_words(self.values["date"]),
                "time": self.values["time"] or "any time",
            }
            return {
                "read_back": {**self.values, **when},
                "next": "It is NOT set yet, so do not say that it is. Ask one question with all the "
                "values, like: Shall I save a reminder to call Anna Koval on Tuesday, 5 January, at "
                "15:00? In Ukrainian: Зберегти нагадування зателефонувати ... у вівторок, 5 січня, "
                "о 15:00?",
            }
        result: dict[str, Any] = {}
        if self.kind is Kind.EDIT:
            name = " ".join(x for x in (self._was["first_name"], self._was["last_name"]) if x)
            result["contact"], result["changes"] = name, changes
            result["next"] = (
                "It is NOT saved yet, so do not say that it is changed. Say whose contact it is and "
                "every change: the old value and the new one, or that the field will be empty. Then "
                "ask whether to save the changes."
            )
        else:
            result["read_back"] = {k: v for k, v in self.values.items() if v}
            result["next"] = (
                "Now say every value above aloud, with the last name spelled, and then ask whether to "
                "save. Never ask without saying the values."
            )
        said = changes if self.kind is Kind.EDIT else self.values
        # Fisher and Fischer sound the same, so the surname is always spelled.
        if "last_name" in said:
            result["last_name_spelled"] = ", ".join(self.values["last_name"].upper())
            result["must_say"] = "The last name letter by letter, as in last_name_spelled."
        if "phone" in said and self.values["phone"]:
            result["phone_in_groups"] = phone_in_groups(self.values["phone"])
        return result

    async def _user_agreed(self) -> bool:
        self._noisy = False
        if self._button_yes:
            return True
        deadline = time.monotonic() + self.transcript_wait_s
        # "Yes" may be the beginning of "yes, but...", so wait until the words stop coming. A yes
        # that came at the last moment gets this time too, within a fixed limit. The words come
        # only after the phrase has ended, so speech in the microphone is waited for as well.
        limit = deadline + max(self.transcript_wait_s, 2 * self.transcript_settle_s)
        hard_limit = time.monotonic() + MAX_HOLD_S
        while (now := time.monotonic()) < (hard_limit if self._still_talking(now) else limit):
            if self.unread():
                return False
            if self._still_talking(now):
                limit = max(limit, now + 2 * self.transcript_settle_s + 0.2)
            elif self._agrees():
                if now - self._utterance_at >= self.transcript_settle_s:
                    return True
            elif now >= deadline:
                return False
            await asyncio.sleep(0.05)
        self._noisy = now >= hard_limit - 0.2 and self._agrees()
        return False

    def _still_talking(self, now: float) -> bool:
        """Is the user speaking, or have they said something that is not in the transcript yet?"""
        silence = now - self.voice_at
        unheard = self.voice_at > self._utterance_at + 0.3
        return silence < QUIET_S or (unheard and silence < TRANSCRIPT_LAG_S)

    async def _save_contact(self) -> dict[str, Any]:
        if self.status is Status.SAVED:
            return {"ok": True, "status": "already_saved", "record_id": self.record_id}
        if self.status is Status.UNKNOWN:
            return _fail(
                "unknown_outcome", "The last save has an unknown result. Do not repeat it."
            )
        if self._asked_version is None or self._asked_version != self.version:
            return _fail(
                "not_confirmed",
                "NOT saved. Call request_confirmation, read the values back and wait for a yes.",
            )
        version = self.version
        if not await self._user_agreed():
            if self._noisy:
                return _fail(
                    "too_noisy",
                    "NOT saved. A yes was heard, but the microphone still hears speech or noise. "
                    "Ask the user to press the Confirm button on the page or to say yes in quiet.",
                )
            return _fail(
                "not_confirmed",
                "NOT saved, do not say that it is. The user has objected. Ask what to change, then call "
                "request_confirmation and read the values back again."
                if self._objected or is_against(self._utterance, self._shown())
                else "NOT saved, do not say that it is. There was no clear yes to a read-back. Say the values if you have "
                "not, and ask the user: yes or no?",
            )
        shown = await self._shown_form()
        if version != self.version or shown != self._snapshot:
            self.values = shown
            self._changed()
            self.status = Status.EDITING
            return _fail("changed", "NOT saved. The form changed after the read-back. Ask again.")

        if not self._button_yes and (
            self.unread() or not self._agrees()
        ):  # "no, wait" during the last check
            return _fail("not_confirmed", "NOT saved. The user has objected. Ask what to change.")
        if not self._button_yes and self._still_talking(time.monotonic()):
            return _fail(
                "not_confirmed",
                "NOT saved. The user has started to speak again. Listen, then answer to it. If it "
                "was nothing important, ask once more: save, yes or no?",
            )
        if self.closing:
            return _fail("closing", "NOT saved. The session is over.")
        self.status = Status.SAVING
        await self.emit_state()
        if self.kind is Kind.REMINDER:
            outcome = await self.crm.save_reminder()
        else:
            outcome = await self.crm.save(allow_duplicate=self._duplicate_version == version)
        if outcome.status == "duplicate":
            self._changed()
            self._duplicate_version = self.version
            self.status = Status.EDITING
            return _fail(
                "duplicate",
                "NOT saved. A similar contact already exists. Tell the user, and ask whether to "
                "change the data, cancel, or create a second one. For a second one call "
                "request_confirmation again.",
                existing=outcome.messages,
            )
        if outcome.status == "invalid":
            self._changed()
            self.status = Status.EDITING
            return _fail("rejected", "NOT saved. The CRM rejected it.", messages=outcome.messages)
        self._forget()  # everything from here on is about another contact
        if self.kind is Kind.REMINDER:
            self._heard_before = ""  # its day says nothing about the next reminder
        if outcome.status == "unknown" or not outcome.record_id:
            self.status = Status.UNKNOWN
            self._unsure = dict(self._snapshot)
            return _fail(
                "unknown_outcome",
                "The CRM did not answer. The data may or may not be saved. Tell the user "
                "exactly that and do not save again.",
            )
        self.record_id = outcome.record_id
        return await self._verify()

    async def _verify(self) -> dict[str, Any]:
        reminder = self.kind is Kind.REMINDER
        try:
            read = self.crm.read_reminder if reminder else self.crm.read_record
            stored = await read(self.record_id)
        except CrmError as e:
            self.status = Status.UNKNOWN
            return _fail("not_verified", f"The CRM accepted the data, but: {e}")
        want = self._snapshot
        if reminder:
            result = self._verified(
                stored, [f for f in REMINDER_FIELDS if not same_value(f, want[f], stored[f])]
            )
            self._reminded = self._reminded or result["ok"]
            return result
        full_name = " ".join(x for x in (want["first_name"], want["last_name"]) if x)
        wrong = [
            f for f in ("email", "phone", *EXTRA_FIELDS) if not same_value(f, want[f], stored[f])
        ]
        if not same_value("name", full_name, stored["name"]):
            wrong.insert(0, "name")
        result = self._verified(stored, wrong)
        if result["ok"]:
            self.current = Found(self.record_id, full_name, want["email"], want["phone"])
            self._found = [
                self.current if x.record_id == self.record_id else x for x in self._found
            ]
        return result

    def _verified(self, stored: Values, wrong: list[str]) -> dict[str, Any]:
        if wrong:
            self.status = Status.UNKNOWN
            return _fail(
                "mismatch",
                "It was saved, but the stored record differs.",
                fields=wrong,
                stored=stored,
            )
        self.status = Status.SAVED
        return {"ok": True, "status": "saved_and_verified", "record": stored}

    async def _cancel(self) -> dict[str, Any]:
        if self.status is Status.SAVED:
            return _fail("already_saved", "It is already saved. This tool cannot delete it.")
        if self.status is Status.UNKNOWN:
            return _fail("unknown_outcome", "The last save has an unknown result. Tell the user.")
        if self.status is Status.IDLE:
            return {"ok": True, "status": "there was no open form, nothing was saved"}
        kept = {
            Kind.EDIT: "the contact is as it was before",
            Kind.REMINDER: "no reminder was saved",
        }
        what = kept.get(self.kind, "nothing was saved")
        if self.kind is Kind.REMINDER:
            await self.crm.discard_reminder()
        else:
            await self.crm.discard()
        self._forget()
        self.kind, self._was = Kind.NEW, {}
        self.values = dict.fromkeys(FIELDS, "")
        self._duplicate_version = None
        self._changed()
        self.status = Status.IDLE
        return {"ok": True, "status": f"discarded, {what}"}


def _fail(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "error": code, "message": message, **extra}


def _name(text: str) -> list[str]:
    return re.sub(r"[’ʼ`]", "'", text.lower()).split()


def _likeness(query: str, name: str) -> float:
    """How much of the asked name is in the found one, word by word."""
    words, known = _name(query), _name(name)
    if not known:
        return 0
    best = [max(difflib.SequenceMatcher(None, w, k).ratio() for k in known) for w in words]
    return sum(best) / len(best)


def _alike(query: str, name: str) -> bool:
    return _likeness(query, name) >= SIMILAR
