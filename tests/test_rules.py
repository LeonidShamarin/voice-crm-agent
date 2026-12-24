import pytest

from voice_agent.rules import (
    claims_saved,
    clean_value,
    ending_was_said,
    is_confirmation,
    same_value,
)


@pytest.mark.parametrize("text", [
    "Yes", "yes please", "Yeah, save it.", "OK", "That's right", "Looks good", "Perfect", "Sounds good", "Of course", "Alright, save it",
    "Yes, you can save it", "Yes, create it", "Yes, add her", "Yes, let's save it", "Yes, go for it",
    "Yes, I'm sure", "Yes, the data is correct", "Well, yes", "Звісно", "Давай", "Угу", "Ну так",
    "Можна зберігати", "Так, створюй", "Так, збережи цей контакт", "Так, дані правильні", "Все правильно",
    "Correct", "go ahead", "Sure, go ahead!", "that is right, yes",
    "Yes, save it. Yes, save it.", "Yes, please save the contact now, thank you",
    "Так", "так, зберігай", "Добре, збережіть", "Підтверджую",
])  # fmt: skip
def test_yes(text):
    assert is_confirmation(text)


def test_yes_with_the_name_on_the_screen():
    assert not is_confirmation("No, save", "No")
    assert is_confirmation("Yes, save Anna Koval", "Anna Koval")
    assert not is_confirmation("Yes, save Anna Kovalenko", "Anna Koval")


@pytest.mark.parametrize("text", [
    "", "No", "yes but change the email", "Yes, wait", "don't save", "Don’t save it", "save it?",
    "okay, what is the email for", "please", "go back", "right", "hmm", "Anna Koval",
    "Yes, actually the last name is Kovalenko", "not yet", "save it later", "do not go ahead",
    "Yes, and make the last name Kovalenko", "Okay, the last name is Kovalenko", "Sure, remove the email",
    "Ok hang on", "Save nothing", "is that correct", "do you save it", "is everything okay", "yes and", "так і",
    "can we save it", "Чи все правильно", "Nah, save it for tomorrow", "Так, прізвище Коваленко", "Please confirm.",
    "ні", "так, але зміни пошту", "не зберігай", "так, а що з телефоном", "зачекай", "поки не треба",
])  # fmt: skip
def test_not_yes(text):
    assert not is_confirmation(text)


@pytest.mark.parametrize("text", [
    "I have created the contact for Anna Koval.", "The contact has been saved.", "It's saved.",
    "Done. The contact is now saved!", "I saved the contact.", "Контакт збережено.",
    "Готово, контакт успішно створено.", "Я зберегла контакт.",
])  # fmt: skip
def test_claims(text):
    assert claims_saved(text)


@pytest.mark.parametrize("text", [
    "Shall I save it?", "The contact is not saved yet.", "Nothing has been saved.", "I'll save it now.",
    "It hasn't been saved.", "Once it is saved, I will tell you.", "A similar contact already exists.",
    "Контакт ще не збережено.", "Зберегти контакт?", "Нічого не збережено.",
    "The contact may or may not be saved.", "It might have been saved.",
])  # fmt: skip
def test_no_claims(text):
    assert not claims_saved(text)


def test_clean_values():
    assert clean_value("email", " Anna@Example.com ") == "anna@example.com"
    assert clean_value("email", "anna @ example.com") == "anna@example.com"
    assert clean_value("phone", "+1 (202) 555-0143") == "+12025550143"
    assert clean_value("last_name", "  O'Brien \n Smith ") == "O'Brien Smith"
    assert clean_value("email", "") == ""
    assert clean_value("last_name", "FISHER") == "Fisher"
    assert clean_value("last_name", "McDonald") == "McDonald"
    assert clean_value("last_name", "Lee") == "Lee"


@pytest.mark.parametrize(("field", "value"), [
    ("email", "anna at example"), ("email", "anna@example"), ("email", "a@b@c.com"), ("phone", "12"),
    ("phone", "202 555 0143"), ("phone", "+1 call me"), ("first_name", "x" * 101),
])  # fmt: skip
def test_bad_values(field, value):
    with pytest.raises(ValueError):
        clean_value(field, value)


@pytest.mark.parametrize(("heard", "ok"), [
    ("anna at example dot com", True), ("anna@example.com.", True), ("dot c o m", True), ("крапка ком", True),
    ("anna at example", False), ("the company is new", False), ("", False),
])  # fmt: skip
def test_ending_was_said(heard, ok):
    assert ending_was_said("anna@example.com", heard) is ok


def test_same_value():
    assert same_value("phone", "+12025550143", "+1 202-555-0143")
    assert not same_value("phone", "+12025550143", "+3802025550143")
    assert same_value("email", "A@b.com", "a@b.com")
    assert not same_value("last_name", "Koval", "koval")
