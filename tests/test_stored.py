# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Finding and changing stored contacts, and reminders."""

from datetime import date, datetime

import pytest

from voice_agent.app import user_clock
from voice_agent.crm.base import FIELDS, SaveResult
from voice_agent.prompts import system_prompt
from voice_agent.reminders import BadTime, clean_when, date_was_said, in_words, other_day
from voice_agent.rules import claims_saved, is_confirmation
from voice_agent.tools import Kind, Status

from .conftest import NOW, agree, fill


def stored(crm, *names, **extra):
    for name in names:
        first, last = name.split()
        n = len(crm.records) + 1
        crm.records[f"id{n}"] = {
            **dict.fromkeys(FIELDS, ""),
            "first_name": first,
            "last_name": last,
            "email": f"{first}@example.com".lower(),
            "phone": "+12025550143",
            **extra,
        }


async def ok(box, name, **args):
    r = await box.call(name, args)
    assert r["ok"], r
    return r


async def remind(box, day="2027-01-05", text="Call back", **args):
    return await box.call("set_reminder", {"text": text, "date": day, **args})


# --- finding ---


async def test_find_changes_nothing(box, crm):
    stored(crm, "Anna Koval", "Peter Miller")
    r = await ok(box, "find_contact", query="Koval")
    assert [x["name"] for x in r["found"]] == ["Anna Koval"] and r["exact"]
    assert box.status is Status.IDLE and crm.saves == 0


async def test_misheard_name_is_only_similar(box, crm):
    stored(crm, "Anna Kovalenko", "Peter Miller")
    r = await ok(box, "find_contact", query="Anna Kovalenka")
    assert [x["name"] for x in r["found"]] == ["Anna Kovalenko"] and not r["exact"]


async def test_nobody_is_found(box, crm):
    stored(crm, "Anna Koval")
    r = await ok(box, "find_contact", query="Zed Quill")
    assert r["found"] == [] and len(crm.searches) <= 5


async def test_find_by_phone_said_without_a_code(box, crm):
    box.country_code = "+1"
    stored(crm, "Anna Koval")
    assert (await ok(box, "find_contact", query="202 555 0143"))["found"]


@pytest.mark.parametrize("query", ["", "a", None, "x" * 101])
async def test_bad_query(box, query):
    assert (await box.call("find_contact", {"query": query}))["error"] == "invalid"


async def test_search_does_not_lose_an_unsaved_form(box, crm):
    await fill(box, last_name="Koval")
    r = await box.call("find_contact", {"query": "Anna"})
    assert r["error"] == "form_open" and not crm.searches


# --- changing ---


async def test_change_a_stored_contact(box, crm, events):
    stored(crm, "Anna Koval", "Peter Miller")
    await ok(box, "find_contact", query="Anna Koval")
    await ok(box, "edit_contact")
    r = await ok(box, "set_field", field="phone", value="+12025550144")
    assert r["was"] == "+12025550143" and "still_empty" not in r
    r = await ok(box, "request_confirmation")
    assert r["changes"] == {"phone": {"was": "+12025550143", "will_be": "+12025550144"}}
    assert r["contact"] == "Anna Koval" and "last_name_spelled" not in r
    state = events.of("state")[-1]
    assert state["form"] == "edit" and state["was"]["phone"] == "+12025550143"
    box.agent_spoke()
    box.user_said("Yes, save the changes")
    assert (await box.call("save_contact"))["status"] == "saved_and_verified"
    assert len(crm.records) == 2 and crm.records["id1"]["phone"] == "+12025550144"
    assert crm.records["id2"]["phone"] == "+12025550143"


async def test_change_needs_a_yes(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await ok(box, "edit_contact", number=1)
    await ok(box, "set_field", field="city", value="Lviv")
    assert (await box.call("save_contact"))["error"] == "not_confirmed"
    await agree(box, "no, wait")
    assert (await box.call("save_contact"))["error"] == "not_confirmed"
    assert crm.records["id1"]["city"] == ""


async def test_nothing_to_save(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await ok(box, "edit_contact")
    assert (await box.call("request_confirmation"))["error"] == "nothing_changed"


async def test_several_people_need_a_choice(box, crm):
    stored(crm, "Anna Koval", "Peter Koval")
    await ok(box, "find_contact", query="Koval")
    assert (await box.call("edit_contact"))["error"] == "which_contact"
    assert (await box.call("edit_contact", {"number": 3}))["error"] == "no_such_number"
    await ok(box, "edit_contact", number=2)
    assert box.values["first_name"] == "Peter"


async def test_no_new_contact_instead_of_a_change(box, crm):
    """After a search set_field must not quietly open an empty form."""
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    r = await box.call("set_field", {"field": "city", "value": "Lviv"})
    assert r["error"] == "no_open_form" and crm.form is None


async def test_edit_without_a_search(box):
    assert (await box.call("edit_contact"))["error"] == "which_contact"


async def test_correct_a_contact_right_after_saving(box, crm):
    await fill(box, first_name="Oliver", last_name="Bennett")
    await agree(box)
    await ok(box, "save_contact")
    assert (await box.call("set_field", {"field": "first_name", "value": "Oscar"}))["ok"] is False
    await ok(box, "edit_contact")
    await fill(box, first_name="Oscar")
    await agree(box)
    await ok(box, "save_contact")
    assert [r["first_name"] for r in crm.records.values()] == ["Oscar"]


async def test_cancelled_change(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await ok(box, "edit_contact")
    await fill(box, city="Lviv")
    assert "as it was" in (await ok(box, "cancel"))["status"]
    assert crm.records["id1"]["city"] == "" and box.kind is Kind.NEW
    assert (await box.call("set_field", {"field": "city", "value": "Kyiv"}))["error"] == (
        "no_open_form"
    )


async def test_new_contact_waits_for_the_change(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await ok(box, "edit_contact")
    assert (await box.call("open_contact_form"))["error"] == "form_open"
    assert (await remind(box))["error"] == "form_open"


async def test_last_name_cannot_be_removed(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await ok(box, "edit_contact")
    await fill(box, last_name="")
    assert (await box.call("request_confirmation"))["error"] == "missing"


async def test_claim_during_a_change(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    assert not box.false_claim("I found Anna Koval, she is saved in the CRM.")
    await ok(box, "edit_contact")
    await fill(box, city="Lviv")
    assert box.false_claim("The changes are saved.")
    assert not box.false_claim("I changed the city. Shall I save it?")


# --- reminders ---


async def test_reminder(box, crm, events):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("Remind me to call her back on Tuesday at three")
    r = await remind(box, time="15:00")
    assert r["ok"] and r["form_shows"]["date"] == "Tuesday, 5 January 2027"
    r = await ok(box, "request_confirmation")
    assert r["read_back"]["time"] == "15:00" and r["read_back"]["contact"] == "Anna Koval"
    assert not crm.tasks and events.of("state")[-1]["form"] == "reminder"
    box.agent_spoke()
    box.user_said("Yes, Tuesday, save the reminder")
    await ok(box, "save_contact")
    assert crm.tasks == {
        "t1": {"contact": "Anna Koval", "task": "Call back", "date": "2027-01-05", "time": "15:00"}
    }


async def test_reminder_needs_a_yes(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box)
    assert (await box.call("save_contact"))["error"] == "not_confirmed"
    await agree(box, "yes, but at four")
    assert (await box.call("save_contact"))["error"] == "not_confirmed" and not crm.tasks


async def test_reminder_about_the_new_contact(box, crm):
    box.user_said("Add Anna Koval and remind me about her on Tuesday")
    await fill(box, first_name="Anna", last_name="Koval")
    assert (await remind(box))["error"] == "form_open"
    await agree(box)
    await ok(box, "save_contact")
    assert (await remind(box))["ok"]
    await agree(box)
    await ok(box, "save_contact")
    box.user_said("And remind me to send the offer, on Tuesday, too")
    assert (await remind(box, text="Send the offer"))["ok"]  # one more about the same person
    assert len(crm.tasks) == 1


async def test_corrected_reminder(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box, time="15:00")
    await agree(box)
    assert (await remind(box, time="16:00"))["ok"]
    assert (await box.call("save_contact"))["error"] == "not_confirmed"
    await agree(box)
    await ok(box, "save_contact")
    assert [t["time"] for t in crm.tasks.values()] == ["16:00"]


async def test_refused_time_cancels_the_yes(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box)
    await agree(box)
    assert (await remind(box, day="2026-12-01"))["problem"] == "reminder_past"
    assert (await box.call("save_contact"))["error"] == "not_confirmed" and not crm.tasks


async def test_wrong_weekday_is_asked_about(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("Remind me on Friday")
    r = await remind(box, day="2027-01-07")
    assert r["error"] == "check_date" and r["expected"] == "Friday, 8 January 2027"
    assert (await remind(box, day="2027-01-08"))["ok"]


async def test_invented_date(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("Remind me to call her")
    assert (await remind(box))["error"] == "not_heard"


async def test_night_hour_is_asked_about(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("tomorrow at three")
    assert (await remind(box, time="03:00"))["error"] == "check_time"
    assert (await remind(box, time="15:00"))["ok"]


async def test_reminder_for_nobody(box):
    assert (await remind(box))["error"] == "which_contact"


async def test_cancelled_reminder(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box)
    assert "no reminder" in (await ok(box, "cancel"))["status"]
    assert crm.task is None and not crm.tasks


async def test_reminder_with_an_unknown_result(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box)
    await agree(box)
    crm.task_result = SaveResult("unknown")
    assert (await box.call("save_contact"))["error"] == "unknown_outcome"
    assert (await box.call("save_contact"))["error"] == "unknown_outcome" and crm.saves == 1


async def test_stored_reminder_differs(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box)
    await agree(box)
    crm.stored_override = {"date": "2027-01-06"}
    r = await box.call("save_contact")
    assert r["error"] == "mismatch" and r["fields"] == ["date"]


async def test_claim_during_a_reminder(box, crm):
    await fill(box, first_name="Anna", last_name="Koval")
    await agree(box)
    await ok(box, "save_contact")
    await remind(box)
    assert box.false_claim("The reminder is set for Tuesday.")
    assert box.false_claim("Нагадування створено.")
    assert not box.false_claim("Anna Koval is saved. Shall I set the reminder for Tuesday?")


async def test_set_field_does_not_touch_a_reminder(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    await remind(box)
    assert (await box.call("set_field", {"field": "note", "value": "x"}))["error"] == "form_open"


# --- dates ---


@pytest.mark.parametrize(
    "heard, day, expected",
    [
        ("on Tuesday", "2027-01-05", ""),
        ("next Tuesday", "2027-01-12", ""),
        ("on Tuesday", "2027-01-06", "2027-01-05"),
        ("not Tuesday, Wednesday", "2027-01-06", ""),
        ("on Friday, no, on the 20th of January", "2027-01-20", ""),
        ("a week from today", "2027-01-11", ""),
        ("tomorrow, to prepare for the Friday meeting", "2027-01-05", ""),
        ("завтра нагадай про зустріч у п'ятницю", "2027-01-05", ""),
        ("у пятницю", "2027-01-08", ""),
        ("двадцятого січня", "2027-01-20", ""),
        ("за тиждень", "2027-01-11", ""),
        ("tomorrow", "2027-01-05", ""),
        ("tomorrow", "2027-01-06", "2027-01-05"),
        ("the day after tomorrow", "2027-01-06", ""),
        ("у вівторок", "2027-01-05", ""),
        ("в п’ятницю", "2027-01-07", "2027-01-08"),
        ("післязавтра", "2027-01-06", ""),
        ("у понеділок", "2027-01-11", ""),
        ("on the fifth of January", "2027-01-05", ""),
    ],
)
def test_other_day(heard, day, expected):
    assert other_day(day, heard, date(2027, 1, 4)) == expected
    assert date_was_said(heard)


@pytest.mark.parametrize(
    "text",
    [
        "remind me to call her",
        "remind me to talk with Anna at 5",
        "нагадай його набрати",
        "I may call",
        "нагадай їй зателефонувати",
        "yes",
    ],
)
def test_no_date(text):
    assert not date_was_said(text)


@pytest.mark.parametrize(
    "day, clock, problem",
    [
        ("2027-02-30", "", "reminder_date"),
        ("Tuesday", "", "reminder_date"),
        ("2027-01-03", "", "reminder_past"),
        ("2027-01-04", "11:59", "reminder_past"),
        ("2027-01-05", "25:00", "reminder_time"),
        ("2030-01-05", "", "reminder_far"),
    ],
)
def test_bad_when(day, clock, problem):
    with pytest.raises(BadTime) as e:
        clean_when(day, clock, NOW)
    assert e.value.details["problem"] == problem


def test_good_when():
    assert clean_when("2027-01-04", "9:05", datetime(2027, 1, 4, 8, 0)) == ("2027-01-04", "09:05")
    assert clean_when("2027-01-04", "", NOW) == ("2027-01-04", "")
    assert in_words("2027-01-05") == "Tuesday, 5 January 2027"


def test_the_clock_of_the_user():
    utc = user_clock("nonsense")()
    assert round((user_clock(120)() - utc).total_seconds() / 60) == 120
    assert abs((user_clock(99999)() - utc).total_seconds()) < 5
    prompt = system_prompt("en", "", NOW)
    assert "Monday, 4 January 2027, 12:00" in prompt
    assert "tomorrow is Tuesday 2027-01-05" in prompt and "Monday 2027-01-18" in prompt


def test_new_words():
    assert is_confirmation("Yes, save the changes") and is_confirmation("Так, постав нагадування")
    assert claims_saved("The contact has been updated.")
    assert claims_saved("Контакт оновлено.") and claims_saved("I've set the reminder.")
    assert not claims_saved("Shall I set the reminder?")
    assert not claims_saved("The reminder is not saved yet.")


# --- found by an audit of the new functions ---


async def pending(box, crm, text="Call back", clock="15:00"):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    r = await remind(box, text=text, time=clock)
    assert r["ok"], r


async def test_word_of_the_task_is_not_a_yes(box, crm):
    await pending(box, crm, text="Cancel the meeting")
    await agree(box, "Okay, cancel")
    assert (await box.call("save_contact"))["error"] == "not_confirmed" and not crm.tasks


@pytest.mark.parametrize(
    "answer, saved",
    [
        ("Yes, set it", True),
        ("Yes, on Tuesday", True),
        ("Yes, tomorrow at three", True),
        ("Yes, at 3", True),
        ("Yes, at 15:00", True),
        ("Так, завтра о третій", True),
        ("Так, у вівторок", True),
        ("Так, встанови нагадування", True),
        ("Yes, at four", False),
        ("Yes, at 5", False),
        ("Yes, at 3:15", False),
        ("Yes, on Wednesday", False),
        ("Yes, at", False),
        ("Так, о четвертій", False),
        ("Так, у середу", False),
    ],
)
async def test_yes_with_the_day_and_time(box, crm, answer, saved):
    await pending(box, crm)
    await agree(box, answer)
    assert (await box.call("save_contact"))["ok"] is saved and len(crm.tasks) == saved


@pytest.mark.parametrize(
    "text, yes",
    [
        ("Так, збережи зміни", True),
        ("Так, зберігай зміни", True),
        ("Так, зберегти ці зміни", True),
        ("Так, зміни телефон", False),
        ("Не зберігай зміни", False),
    ],
)
def test_save_the_changes_in_ukrainian(text, yes):
    assert is_confirmation(text) is yes


async def test_numbers_stay_with_their_people(box, crm):
    stored(crm, "Anna Koval", "Peter Koval")
    await ok(box, "find_contact", query="Koval")
    await ok(box, "edit_contact", number=2)
    await fill(box, city="Lviv")
    await agree(box)
    await ok(box, "save_contact")
    assert (await ok(box, "edit_contact"))["values"]["first_name"] == "Peter"  # at hand
    await box.call("cancel")
    assert (await ok(box, "edit_contact", number=1))["values"]["first_name"] == "Anna"


async def test_reminder_for_the_second_result_can_be_corrected(box, crm):
    stored(crm, "Anna Koval", "Peter Koval")
    await ok(box, "find_contact", query="Koval")
    assert (await remind(box, number=2, time="15:00"))["ok"]
    assert (await remind(box, number=2, time="16:00"))["ok"]
    assert box.values["contact"] == "Peter Koval" and box.values["time"] == "16:00"
    assert (await remind(box, number=1, time="16:00"))["ok"]
    assert box.values["contact"] == "Anna Koval"


async def test_failed_search_forgets_the_previous_person(box, crm):
    await pending(box, crm)
    await agree(box)
    await ok(box, "save_contact")
    assert (await ok(box, "find_contact", query="Zed Quill"))["found"] == []
    assert (await remind(box))["error"] == "which_contact"
    assert (await box.call("edit_contact"))["error"] == "which_contact"


async def test_nobody_found_does_not_open_a_new_form(box, crm):
    await ok(box, "find_contact", query="Zed Quill")
    r = await box.call("set_field", {"field": "city", "value": "Lviv"})
    assert r["error"] == "no_open_form"
    await ok(box, "open_contact_form")
    await fill(box, last_name="Quill")


async def test_unclear_reminder_is_not_repeated(box, crm):
    await pending(box, crm)
    await agree(box)
    crm.task_result = SaveResult("unknown")
    await box.call("save_contact")
    assert (await remind(box, time="15:00"))["error"] == "unknown_outcome"
    box.user_said("Then tomorrow at four")
    assert (await remind(box, time="16:00"))["ok"] and crm.saves == 1


async def test_false_claims_about_a_reminder(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    assert box.false_claim("The reminder to call Anna Koval is set.")
    await remind(box)
    for text in ("It is saved.", "Збережено.", "The reminder has been scheduled."):
        assert box.false_claim(text), text
    await agree(box)
    await ok(box, "save_contact")
    assert not box.false_claim("The reminder is set. Anything else?")


async def test_date_corrected_after_the_read_back(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("Remind me to call her on Friday")
    assert (await remind(box, day="2027-01-08"))["ok"]
    box.agent_spoke("On Friday?")
    box.user_said("No, on the 20th of January")
    assert (await remind(box, day="2027-01-20"))["ok"]
    box.agent_spoke("Wednesday?")
    box.user_said("and at four")
    assert (await remind(box, day="2027-01-20", time="16:00"))["ok"]


async def test_morning_is_asked_about_only_once(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("tomorrow at six")
    assert (await remind(box, time="06:00"))["error"] == "check_time"
    box.agent_spoke("Morning or evening?")
    box.user_said("In the morning")
    assert (await remind(box, time="06:00"))["ok"]


async def test_beginning_of_a_name_is_not_an_exact_match(box, crm):
    stored(crm, "Anna Kovalenko")
    assert not (await ok(box, "find_contact", query="Koval"))["exact"]
    stored(crm, "Peter Koval")
    r = await ok(box, "find_contact", query="koval")
    assert r["exact"] and [x["name"] for x in r["found"]] == ["Peter Koval"]


async def test_date_said_before_the_contact_was_saved(box, crm):
    box.user_said("Add Anna Koval and remind me to call her on Friday")
    await fill(box, first_name="Anna", last_name="Koval")
    await agree(box)
    await ok(box, "save_contact")
    assert (await remind(box, day="2027-01-07"))["error"] == "check_date"
    assert (await remind(box, day="2027-01-08"))["ok"]


async def test_day_of_the_last_reminder_is_not_used_again(box, crm):
    stored(crm, "Anna Koval")
    await ok(box, "find_contact", query="Koval")
    box.user_said("Remind me on Tuesday to call her")
    await remind(box)
    await agree(box)
    await ok(box, "save_contact")
    box.user_said("Also remind me to send the offer")
    assert (await remind(box, text="Send the offer"))["error"] == "not_heard"
