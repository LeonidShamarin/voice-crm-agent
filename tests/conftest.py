# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
from datetime import datetime

import pytest

from voice_agent.crm.base import FIELDS, CrmError, Found, NoSuchCompany, SaveResult
from voice_agent.tools import ToolBox

NOW = datetime(2027, 1, 4, 12, 0)  # a Monday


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
        self.editing = None
        self.task = None
        self.task_for = None
        self.tasks = {}
        self.task_result = None
        self.searches = []

    async def open_form(self):
        self.form, self.editing = dict.fromkeys(FIELDS, ""), None

    async def find(self, query):
        self.searches.append(query)
        rows = [
            Found(k, f"{r['first_name']} {r['last_name']}".strip(), r["email"], r["phone"])
            for k, r in self.records.items()
        ]
        q = query.lower()
        return [
            x
            for x in rows
            if x.name.lower().startswith(q)
            or any(w.startswith(q) for w in x.name.lower().split())
            or q in (x.email, x.phone)
        ][:5]

    async def open_record(self, record_id):
        self.form, self.editing = dict(self.records[record_id]), record_id
        return dict(self.form)

    async def open_reminder(self, record_id):
        self.task_for, self.task = record_id, {}

    async def fill_reminder(self, values):
        r = self.records[self.task_for]
        name = f"{r['first_name']} {r['last_name']}".strip()
        self.task = {**values, "contact": name}
        return dict(self.task)

    async def read_reminder_form(self):
        if self.task is None:
            raise CrmError("no form")
        return dict(self.task)

    async def save_reminder(self):
        self.saves += 1
        if self.task_result:
            return self.task_result
        self.tasks[f"t{len(self.tasks) + 1}"] = self.task
        self.task = None
        return SaveResult("saved", record_id=f"t{len(self.tasks)}")

    async def read_reminder(self, record_id):
        if self.read_fails:
            raise CrmError("cannot open")
        return {**self.tasks[record_id], **self.stored_override}

    async def discard_reminder(self):
        self.task = None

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
        rid = self.editing or f"id{len(self.records) + 1}"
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
    return ToolBox(crm, events, transcript_wait_s=0.05, transcript_settle_s=0, now=lambda: NOW)


async def fill(box, **values):
    for field, value in values.items():
        assert (await box.call("set_field", {"field": field, "value": value}))["ok"]


async def agree(box, text="Yes, save it"):
    assert (await box.call("request_confirmation"))["ok"]
    box.agent_spoke()
    box.user_said(text)
