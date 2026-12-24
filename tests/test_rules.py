import pytest

from voice_agent.contacts import BadValue, similar_domain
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


@pytest.mark.parametrize(
    ("value", "problem", "words"),
    [
        ("+380 67 123 45", "phone_length", "after +380 there must be 9 digits, but there are 7"),
        ("+380 67 123 45 678", "phone_length", "Too many digits"),
        ("+1 555 0143", "phone_length", "after +1 there must be 10 digits, but there are 7"),
        ("+380 11 123 45 67", "phone_code", "has no numbers"),
        ("+999 123 456 789", "phone_country", "no country"),
        ("067 123 45 67", "phone_country", "no + with the country code"),
        ("+1 call me", "phone_characters", "only digits"),
        ("+380 067 123 45 6", "phone_length", "9 digits, but there are 8"),
        ("+44 7911 12345", "phone_length", "10 digits, but there are 9"),
    ],
)
def test_wrong_phone_is_explained(value, problem, words):
    with pytest.raises(BadValue) as e:
        clean_value("phone", value)
    assert e.value.details["problem"] == problem and words in str(e.value)


def test_phones_of_different_countries():
    for value, clean in {
        "+380 67 123 45 67": "+380671234567",
        "+38 (067) 123-45-67": "+380671234567",
        "+380 067 123 45 67": "+380671234567",  # the extra zero of the local form
        "+44 20 7946 0958": "+442079460958",
        "+49 1512 3456789": "+4915123456789",
        "+48 512 345 678": "+48512345678",
    }.items():
        assert clean_value("phone", value) == clean


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("anna.example.com", "email_at"), ("anna@company.con", "email_ending"), ("a@b@c.com", "email_at"), ("@example.com", "email_name"),
        ("anna@", "email_domain"), ("anna@example", "email_ending"), ("anna@example.c", "email_ending"),
        ("anna..k@example.com", "email_dot"), ("anna.@example.com", "email_dot"),
        ("анна@example.com", "email_characters"), ("an,na@example.com", "email_characters"),
        ("anna@exa_mple.com", "email_characters"),
    ],
)  # fmt: skip
def test_wrong_email_is_explained(value, problem):
    with pytest.raises(BadValue) as e:
        clean_value("email", value)
    assert e.value.details["problem"] == problem


def test_similar_domain():
    assert (
        similar_domain("a@gmial.com") == "gmail.com" and similar_domain("a@gmail.co") == "gmail.com"
    )
    for fine in ("a@gmail.com", "a@mail.com", "a@ukr.net", "a@company.com.ua", "a@example.org"):
        assert not similar_domain(fine), fine


def test_local_phone_format():
    for said in ("067 123 45 67", "380671234567", "0671234567", "00380 67 123 45 67"):
        assert clean_value("phone", said, "+380") == "+380671234567"
    assert clean_value("phone", "202 555 0143", "+1") == "+12025550143"
    with pytest.raises(BadValue) as e:
        clean_value("phone", "067 123 45", "+380")
    assert "first 0 there must be 10 digits, but there are 8" in str(e.value)
    assert e.value.details == {
        "problem": "phone_length", "prefix": "", "expected": "10", "got": 8,
    }  # fmt: skip


def test_unusual_number_is_possible():
    with pytest.raises(BadValue) as e:
        clean_value("phone", "+1 555 123 4567")
    assert e.value.possible == "+15551234567"
    with pytest.raises(BadValue) as e:
        clean_value("phone", "+380 67 123 45")
    assert e.value.possible == ""


def test_email_written_as_words():
    assert clean_value("email", "bob at gmail dot com") == "bob@gmail.com"
    assert similar_domain("a@ykr.net") == "ukr.net" and not similar_domain("a@cloud.com")
