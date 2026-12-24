"""The agent's tools and the rules that guard them.

The model can only call what is listed here. Saving needs three things that the model
cannot fake: a read-back of the current form version, a clear yes from the user that came
after it, and a form that still shows the same values.
"""

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import Any

from .contacts import BadValue, phone_in_groups, similar_domain
from .crm.base import FIELDS, CrmDriver, CrmError, Values
from .rules import (
    claims_saved,
    clean_value,
    ending_was_said,
    has_objection,
    is_confirmation,
    same_value,
)

Emit = Callable[..., Awaitable[None]]

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "open_contact_form",
        "description": "Open an empty 'create contact' form. Call it before filling fields.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "set_field",
        "description": (
            "Type one value into the form, or replace it. An empty value clears the field. "
            "Returns what the form really contains now."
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
            "Save the contact. Works only after request_confirmation and a clear yes from the "
            "user. It also opens the stored record and checks it."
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


class Status(StrEnum):
    IDLE = "idle"
    EDITING = "editing"
    CONFIRMING = "confirming"
    SAVING = "saving"
    SAVED = "saved"
    UNKNOWN = "unknown"


class ToolBox:
    def __init__(
        self,
        crm: CrmDriver,
        emit: Emit,
        max_calls: int = 80,
        transcript_wait_s: float = 1.5,
        transcript_settle_s: float = 0.4,
        country_code: str = "",
    ):
        self.crm = crm
        self.emit = emit
        self.max_calls = max_calls
        self.transcript_wait_s = transcript_wait_s
        self.transcript_settle_s = transcript_settle_s
        self.country_code = country_code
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
        self._button_yes = False
        self._duplicate_version: int | None = None
        self._utterance = ""
        self._utterance_open = False
        self._heard = ""
        self._utterances = 0
        self._words = 0  # pieces of the user's speech so far
        self._doubts: dict[tuple[str, str], int] = {}  # what the user was asked about, and when
        self._refused_phone: tuple[str, int] | None = None
        self._failures: dict[str, int] = {}

    # --- what the conversation layer reports ------------------------------------------

    def user_said(self, text: str) -> None:
        """Streaming transcript of the user, or a typed message."""
        text = re.sub(r"<[^<>]*>", "", text)  # marks like <noise> are not words
        if not re.search(r"\w", text):
            if self._utterance_open:
                self._utterance += text
            return
        if not self._utterance_open:
            self._utterance, self._utterance_open = "", True
            self._utterances += 1
            text = " " + text
        self._utterance += text
        self._words += 1
        self._utterance_at = time.monotonic()
        if has_objection(self._utterance, self._shown()):
            self._button_yes = False  # "no, wait" after the button takes the yes back
        self._heard = (self._heard + text)[-4000:]

    def agent_spoke(self) -> None:
        self._utterance_open = False
        if self._asked_version is not None and not self._question_heard:
            self._question_heard = True
            self._utterance = ""  # whatever was said before the question is not an answer

    def _shown(self) -> str:
        return " ".join(self.values.values())

    def _agrees(self) -> bool:
        """Is the last thing the user said after the read-back a clear yes?"""
        return self._question_heard and is_confirmation(self._utterance, self._shown())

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
        self._utterance, self._utterance_open = "", False

    def false_claim(self, agent_text: str) -> bool:
        if self.record_id or self.status in (Status.SAVED, Status.UNKNOWN):
            return False  # a record does exist, so speaking about it is not a lie
        return claims_saved(agent_text, self._saved_names)

    def summary(self) -> str:
        filled = ", ".join(f"{k}={v!r}" for k, v in self.values.items() if v) or "empty"
        return f"form status: {self.status.value}; values: {filled}"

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
        )

    @staticmethod
    def _args(name: str, args: dict[str, Any]) -> dict[str, Any]:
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

    async def _open_contact_form(self) -> dict[str, Any]:
        if self.status in (Status.EDITING, Status.CONFIRMING):
            try:
                self.values = await self.crm.read_form()
                return {"ok": True, "note": "The form is already open.", "values": self.values}
            except CrmError:
                pass  # the page has lost the form, open a new one
        await self._new_form()
        return {"ok": True, "values": self.values}

    async def _new_form(self) -> None:
        await self.crm.open_form()
        if self.record_id:
            self._saved_names += (self.values["last_name"],)
        self.values = dict.fromkeys(FIELDS, "")
        self.record_id = None
        self._duplicate_version = None
        self._failures.clear()
        self._changed()
        self.status = Status.EDITING

    async def _set_field(self, field: str, value: str) -> dict[str, Any]:
        if self.status is Status.UNKNOWN:
            return _fail("unknown_outcome", "The last save has an unknown result. Tell the user.")
        if self.status is Status.SAVED:
            return _fail(
                "already_saved",
                "This contact is saved and cannot be edited here. For another contact call "
                "open_contact_form.",
            )
        value, refusal = await self._check(field, value)
        if refusal:
            return self._refuse(field, refusal)
        self._failures.pop(field, None)
        if self.status is Status.IDLE:
            await self._new_form()
        self._changed()
        self.status = Status.EDITING
        actual = await self.crm.set_field(field, value)
        self.values = {**self.values, field: actual.strip()}
        if not same_value(field, value, actual):
            return _fail("mismatch", f"The form shows {actual!r} instead of {value!r}.")
        result = {"ok": True, "field": field, "form_shows": actual}
        if empty := [f for f in FIELDS if not self.values[f]]:
            result["still_empty"] = empty
            result["next"] = (
                "Set the ones the user has already given. If the user has declined the rest or "
                "said that is all, do not ask about them: call request_confirmation now."
            )
        return result

    async def _check(self, field: str, value: str) -> tuple[str, dict[str, Any] | None]:
        """The clean value, or a refusal that says what is wrong with it."""
        if field == "phone" and value and not await self._new_words(value):
            return value, _fail(
                "not_heard",
                "The user has not said a new number yet. Never complete a number yourself: say "
                "what is wrong and ask for the whole number.",
            )
        try:
            value = clean_value(field, value, self.country_code)
        except BadValue as e:
            if not (e.possible and self._confirmed(e.details["problem"], e.possible)):
                if field == "phone":
                    self._refused_phone = (re.sub(r"\D", "", value), self._words)
                extra = {}
                if e.possible:
                    extra["next"] = (
                        "If the user says that the number is right, call set_field with it again."
                    )
                return value, _fail("invalid", str(e), **e.details, **extra)
            value = e.possible
        except ValueError as e:
            return value, _fail("invalid", str(e))
        if field != "email" or not value:
            return value, None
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

    def _refuse(self, field: str, refusal: dict[str, Any]) -> dict[str, Any]:
        """The user wanted another value, so an earlier yes must not save the old one."""
        if self.status in (Status.EDITING, Status.CONFIRMING):
            self._changed()
            self.status = Status.EDITING
        if old := self.values[field]:
            refusal["form_still_shows"] = old
        self._failures[field] = self._failures.get(field, 0) + 1
        if self._failures[field] >= 2:
            refusal["offer_typing"] = (
                "This has failed more than once. Offer to type the value in the text box on the "
                "page, or to leave this field empty."
            )
        return refusal

    async def _new_words(self, phone: str) -> bool:
        """After a refused number a different one needs new words from the user."""
        if not self._refused_phone or not self._heard:
            return True
        old, words = self._refused_phone
        new = re.sub(r"\D", "", phone)
        if old.endswith(new.lstrip("0")) or new.endswith(old.lstrip("0")):
            return True  # the same digits, for example with the country code
        deadline = time.monotonic() + self.transcript_wait_s
        while self._words == words and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        return self._words != words

    def _answered(self, reason: str, value: str) -> bool:
        """Was the user asked about this very value, and have they answered since?"""
        return self._utterances > self._doubts.get((reason, value), self._utterances)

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

    async def _read_form(self) -> dict[str, Any]:
        if self.status in (Status.EDITING, Status.CONFIRMING):
            self.values = await self.crm.read_form()
        return {"ok": True, "status": self.status.value, "values": self.values}

    async def _request_confirmation(self) -> dict[str, Any]:
        if self.status not in (Status.EDITING, Status.CONFIRMING):
            return _fail("nothing_to_confirm", f"The form status is {self.status.value}.")
        self.values = await self.crm.read_form()
        if not self.values["last_name"]:
            return _fail("missing", "Last name is required. Ask the user for it.")
        self._asked_version = self.version
        self._snapshot = dict(self.values)
        self._question_heard = False
        self._button_yes = False
        self.status = Status.CONFIRMING
        result = {"ok": True, "read_back": {k: v for k, v in self.values.items() if v}}
        # Fisher and Fischer sound the same, so the surname is always spelled.
        result["last_name_spelled"] = ", ".join(self.values["last_name"].upper())
        if self.values["phone"]:
            result["phone_in_groups"] = phone_in_groups(self.values["phone"])
        if self._duplicate_version == self.version:
            result["warning"] = "A similar contact already exists. Ask if a second one is needed."
        return result

    async def _user_agreed(self) -> bool:
        if self._button_yes:
            return True
        deadline = time.monotonic() + self.transcript_wait_s
        # "Yes" may be the beginning of "yes, but...", so wait until the words stop coming. A yes
        # that came at the last moment gets this time too, within a fixed limit.
        limit = deadline + max(self.transcript_wait_s, 2 * self.transcript_settle_s)
        while (now := time.monotonic()) < limit:  # the transcript may lag behind the tool call
            if self._agrees():
                if now - self._utterance_at >= self.transcript_settle_s:
                    return True
            elif now >= deadline:
                return False
            await asyncio.sleep(0.05)
        return False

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
            return _fail(
                "not_confirmed", "NOT saved. There was no clear yes. Ask the user: yes or no?"
            )
        shown = await self.crm.read_form()
        if version != self.version or shown != self._snapshot:
            self.values = shown
            self._changed()
            self.status = Status.EDITING
            return _fail("changed", "NOT saved. The form changed after the read-back. Ask again.")

        if not self._button_yes and not self._agrees():  # "no, wait" during the last check
            return _fail("not_confirmed", "NOT saved. The user has objected. Ask what to change.")
        if self.closing:
            return _fail("closing", "NOT saved. The session is over.")
        self.status = Status.SAVING
        await self.emit_state()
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
        if outcome.status == "unknown" or not outcome.record_id:
            self.status = Status.UNKNOWN
            return _fail(
                "unknown_outcome",
                "The CRM did not answer. The contact may or may not be saved. Tell the user "
                "exactly that and do not save again.",
            )
        self.record_id = outcome.record_id
        return await self._verify()

    async def _verify(self) -> dict[str, Any]:
        try:
            stored = await self.crm.read_record(self.record_id)
        except CrmError as e:
            self.status = Status.UNKNOWN
            return _fail("not_verified", f"The CRM accepted the contact, but: {e}")
        want = self._snapshot
        full_name = " ".join(x for x in (want["first_name"], want["last_name"]) if x)
        wrong = [f for f in ("email", "phone") if not same_value(f, want[f], stored[f])]
        if not same_value("name", full_name, stored["name"]):
            wrong.insert(0, "name")
        if wrong:
            self.status = Status.UNKNOWN
            return _fail(
                "mismatch",
                "The contact was saved, but the record differs.",
                fields=wrong,
                stored=stored,
            )
        self.status = Status.SAVED
        return {"ok": True, "status": "saved_and_verified", "record": stored}

    async def _cancel(self) -> dict[str, Any]:
        if self.status is Status.SAVED:
            return _fail(
                "already_saved", "The contact is already saved. This tool cannot delete it."
            )
        if self.status is Status.UNKNOWN:
            return _fail("unknown_outcome", "The last save has an unknown result. Tell the user.")
        if self.status is Status.IDLE:
            return {"ok": True, "status": "there was no open form, nothing was saved"}
        await self.crm.discard()
        self.values = dict.fromkeys(FIELDS, "")
        self._duplicate_version = None
        self._changed()
        self.status = Status.IDLE
        return {"ok": True, "status": "discarded, nothing was saved"}


def _fail(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "error": code, "message": message, **extra}
