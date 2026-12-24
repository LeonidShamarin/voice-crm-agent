# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""What the agent needs from a CRM. Everything EspoCRM-specific stays in espo.py."""

from dataclasses import dataclass, field
from typing import Literal, Protocol

MAIN_FIELDS = ("first_name", "last_name", "email", "phone")
EXTRA_FIELDS = ("company", "city", "country", "note")  # filled when mentioned, never asked for
FIELDS = MAIN_FIELDS + EXTRA_FIELDS
# date is YYYY-MM-DD, time is HH:MM or empty
REMINDER_FIELDS = ("contact", "task", "date", "time")
Values = dict[str, str]

SaveStatus = Literal["saved", "duplicate", "invalid", "unknown"]


@dataclass
class SaveResult:
    status: SaveStatus
    record_id: str | None = None
    messages: list[str] = field(default_factory=list)


class CrmError(RuntimeError):
    """The CRM did not do what was asked. The message is safe to show to the user."""


class NoSuchCompany(CrmError):
    """The company is not in the CRM. `close` are the names that were found instead."""

    def __init__(self, close: list[str]):
        super().__init__("There is no such company in the CRM.")
        self.close = close


@dataclass
class Found:
    """One row of the search results."""

    record_id: str
    name: str
    email: str = ""
    phone: str = ""


class CrmDriver(Protocol):
    async def open_form(self) -> None: ...
    async def find(self, query: str) -> list[Found]:
        """Search the contacts by a name, an email or a phone number."""
        ...

    async def open_record(self, record_id: str) -> Values:
        """Open a stored contact for editing and return what its form contains."""
        ...

    async def open_reminder(self, record_id: str) -> None:
        """Open the form of a new task that belongs to this contact."""
        ...

    async def fill_reminder(self, values: Values) -> Values: ...
    async def read_reminder_form(self) -> Values: ...
    async def save_reminder(self) -> SaveResult: ...
    async def read_reminder(self, record_id: str) -> Values:
        """Open the stored task from scratch and read it back."""
        ...

    async def discard_reminder(self) -> None: ...
    async def set_field(self, name: str, value: str) -> str:
        """Fill a field and return what the form really contains afterwards."""
        ...

    async def create_company(self, name: str) -> str:
        """Create a company from the open form and link it. Returns what the form shows."""
        ...

    async def read_form(self) -> Values: ...
    async def save(self, allow_duplicate: bool = False) -> SaveResult: ...
    async def read_record(self, record_id: str) -> Values:
        """Open the stored record from scratch and read it back."""
        ...

    async def discard(self) -> None: ...
