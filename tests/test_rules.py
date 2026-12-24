# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
import pytest

from voice_agent.contacts import BadValue, similar_domain
from voice_agent.rules import (
    claims_saved,
    clean_value,
    ending_was_said,
    is_against,
    is_confirmation,
    same_value,
    spelled,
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
        "problem": "phone_length", "prefix": "", "expected": "10", "got": 8, "unfinished": True,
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


def test_country_code_said_without_plus():
    assert clean_value("phone", "380964828902", "+1") == "+380964828902"
    assert clean_value("phone", "+1 380 234 0143") == "+13802340143"
    assert clean_value("phone", "380964828902") == "+380964828902"
    with pytest.raises(BadValue) as e:
        clean_value("phone", "380 96 48", "+1")
    assert e.value.details["prefix"] == "+380" and e.value.details["got"] == 4


@pytest.mark.parametrize("said", ["380 96 48 28 9", "20255501433", "61255501433"])
def test_number_is_never_moved_to_another_country(said):
    """Not an Ohio number, and one extra digit does not make an American number Egyptian."""
    with pytest.raises(BadValue) as e:
        clean_value("phone", said, "+1")
    assert e.value.details["problem"] == "phone_length"


@pytest.mark.parametrize("said", [
    "Mhm", "Uh-huh", "Hmm, yes", "Yes, the email is correct", "Yes, the number is right",
    "Ок", "Все ок", "Ем, так", "Гм, так", "Так, номер правильний", "Да", " yes yes",
])  # fmt: skip
def test_natural_yes(said):
    assert is_confirmation(said)


@pytest.mark.parametrize("said", [
    "Okay, I would like to add", "Okay, so", "Sure, add", "I'm fine, thanks", "Так, я",
    "Yes, the number", "Yes, the last name is", "The number is correct", "Так, прізвище",
])  # fmt: skip
def test_unfinished_or_partial_yes(said):
    assert not is_confirmation(said)


def test_more_false_claims():
    assert claims_saved("Saved!") and claims_saved("Контакт додано.")
    assert claims_saved("The contact has been added.") and not claims_saved("I added the email.")


@pytest.mark.parametrize("said", [
    "Correct it", "Please correct it", "Okay, correct the contact", "Добре, зараз", "Так, зараз",
    "Okay, can you", "Yes, that's", "Okay, is everything correct", "Okay, I'm good", "Okay, now",
])  # fmt: skip
def test_sounds_like_a_yes_but_is_not(said):
    assert not is_confirmation(said)


@pytest.mark.parametrize("said", [
    "Looks good to me", "I agree", "Згоден", "Згодна", "Саме так", "Так, дані вірні", "Mm-hmm",
    "Yes, save it now", "Yes, it is",
])  # fmt: skip
def test_other_yes(said):
    assert is_confirmation(said)


@pytest.mark.parametrize("said", [
    "The contact is saved, would you like to add another?", "Contact saved.", "I saved it.",
    "I've added the contact.", "Контакт збережено, бажаєте додати ще одного?",
    "Контакт успішно додано.",
])  # fmt: skip
def test_claim_forms(said):
    assert claims_saved(said)


def test_question_is_not_a_claim():
    assert not claims_saved("Is the contact saved?") and not claims_saved("So, is it saved?")


def test_ending_is_a_whole_word():
    assert not ending_was_said("a@b.com", "додай людину з компанії")
    assert not ending_was_said("a@b.org", "Георгій") and ending_was_said("a@b.com", "крапка ком")


def test_more_phone_forms():
    assert clean_value("phone", "(+47) 22 34 56 78", "+1") == "+4722345678"
    with pytest.raises(BadValue) as e:
        clean_value("phone", "067 123 45 67", "+1")
    assert e.value.details["problem"] == "phone_country"
    assert clean_value("email", "anna dot koval@gmail.com") == "anna.koval@gmail.com"


def test_spelled_name():
    assert spelled("It is Kowalsky. K O W A L S K Y.", "Kowalski") == "Kowalsky"
    assert spelled("K-O-W-A-L-S-K-I", "Kowalski") == ""
    assert spelled("add a K O W A L S K I", "Kowalski") == ""
    assert spelled("Ш, Е, В, Ч, У, К", "Шевчик") == "Шевчук"
    assert spelled("I am J. K. Rowling", "Bennett") == ""


def test_saved_field_is_not_a_saved_contact():
    assert not claims_saved("The phone number is saved.") and not claims_saved("Номер збережено.")
    assert claims_saved("The contact with this phone number is saved.")


@pytest.mark.parametrize(
    ("heard", "value", "other"),
    [
        ("O B R I E N", "O'Brien", ""),
        ("S M I T H J O N E S", "Smith-Jones", ""),
        ("Д Е М апостроф Я Н Е Н К О", "Дем'яненко", ""),
        ("M I double L E R", "Miller", ""),
        ("John, J O H N, Johnson", "Johnson", "John"),
        ("K as in king, W A L S K Y", "Kowalsky", ""),
        ("N O W A K O W S K A", "Nowak-Kowalska", ""),
        ("K O V A L S K Y at example dot com", "Kovalski", ""),
    ],
)
def test_letters_that_are_no_correction(heard, value, other):
    assert spelled(heard, value, other) == ""


@pytest.mark.parametrize(
    "text",
    ["Yes, but change the email", "Nah", "Change the email", "That's incorrect", "Зміни пошту",
     "The email is other@example.com"],
)  # fmt: skip
def test_objections(text):
    assert is_against(text, "Anna Koval anna@example.com")


def test_not_an_objection():
    assert not is_against("The email is anna@example.com", "Anna Koval anna@example.com")
    assert not is_against("Yes, save it") and not is_against("What is the phone for?")


def test_first_name_is_not_an_earlier_contact():
    assert claims_saved("The contact is saved with the first name Anna.", ("Koval",))


def test_ukrainian_words_for_the_at_sign():
    assert clean_value("email", "marko7 равлик ukr.net") == "marko7@ukr.net"
    for wrong in ("marko7@ravlyk.net", "marko@sobaka.ukr.net"):
        with pytest.raises(ValueError, match="mean the @ sign"):
            clean_value("email", wrong)
