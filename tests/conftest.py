# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
import pytest

from voice_agent.crm.base import FIELDS, CrmError, NoSuchCompany, SaveResult
from voice_agent.tools import ToolBox


class FakeCrm:
    """In-memory CRM with switches for every failure the real one has shown."""

    def __init__(self):
        self.form = None
        self.records = {}
        self.save_result = None
        self.saves = 0
        self.companies = ["Northwind"]
        self.read_fails = False
        self.stored_override = {}
        self.during_save = None
        self.page = None

    async def open_form(self):
        self.form = dict.fromkeys(FIELDS, "")

    async def create_company(self, name):
        self.companies.append(name)
        return await self.set_field("company", name)

    async def set_field(self, name, value):
        if name == "company" and value and value not in self.companies:
            raise NoSuchCompany([])
        self.form[name] = value
        return value

    async def read_form(self):
        if self.form is None:
            raise CrmError("no form")
        return dict(self.form)

    async def save(self, allow_duplicate=False):
        self.saves += 1
        self.allow_duplicate = allow_duplicate
        if self.during_save:
            await self.during_save()
        if self.save_result and not (self.save_result.status == "duplicate" and allow_duplicate):
            return self.save_result
        rid = f"id{len(self.records) + 1}"
        self.records[rid] = dict(self.form)
        self.form = None
        return SaveResult("saved", record_id=rid)

    async def read_record(self, record_id):
        if self.read_fails:
            raise CrmError("cannot open")
        r = self.records[record_id]
        name = f"{r['first_name']} {r['last_name']}".strip()
        return {**r, "name": name, **self.stored_override}

    async def discard(self):
        self.form = None


class Events(list):
    async def __call__(self, kind, **data):
        self.append((kind, data))

    def kinds(self):
        return [k for k, _ in self]

    def of(self, kind):
        return [d for k, d in self if k == kind]


@pytest.fixture
def crm():
    return FakeCrm()


@pytest.fixture
def events():
    return Events()


@pytest.fixture
def box(crm, events):
    return ToolBox(crm, events, transcript_wait_s=0.05, transcript_settle_s=0)


async def fill(box, **values):
    for field, value in values.items():
        assert (await box.call("set_field", {"field": field, "value": value}))["ok"]


async def agree(box, text="Yes, save it"):
    assert (await box.call("request_confirmation"))["ok"]
    box.agent_spoke()
    box.user_said(text)
