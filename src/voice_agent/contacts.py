# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Is this a real-looking phone number or email? If not, say exactly what is wrong.

The text goes to the model, which tells the user in their language. `problem` and the numbers
next to it go to the page.
"""

import difflib
import re

import phonenumbers
from phonenumbers.phonemetadata import PhoneMetadata

ADVICE = {
    "address": " The field was not changed. Tell the user exactly this and ask for the address again.",
    "number": " The field was not changed. Say the digits you have, say what is wrong, and let the "
    "user go on from there or correct one part. Then call set_field with the whole number.",
}
SAID_WITHOUT_PLUS = ("380",)  # "three eight zero, sixty seven..." is a Ukrainian number


class BadValue(ValueError):
    def __init__(self, what: str, text: str, problem: str, **details: object):
        super().__init__(text + ADVICE[what])
        self.details = {"problem": problem, **details}
        # A value that is unusual but possible: accepted if the user says that it is right.
        self.possible = ""


def _data(country: int):
    region = phonenumbers.region_code_for_country_code(country)
    return PhoneMetadata.metadata_for_region_or_calling_code(country, region)


def _lengths(country: int, kinds: tuple[str, ...]) -> tuple[int, ...]:
    """How many digits numbers of these kinds have after the country code."""
    data, found = _data(country), set()
    for kind in kinds:
        if data and (rules := getattr(data, kind)):
            found.update(x for x in rules.possible_length if x > 0)
    return tuple(sorted(found))


def _spoken(lengths: tuple[int, ...]) -> str:
    if len(lengths) > 3:
        return f"from {lengths[0]} to {lengths[-1]}"
    return " or ".join(map(str, lengths))


def clean_phone(value: str, country_code: str = "") -> str:
    """`country_code` is the usual country of the user, for numbers said the local way."""
    digits = re.sub(r"\D", "", value)
    if not digits or re.search(r"[^\d\s()+.\-]", value):
        raise BadValue("number", "A phone number can contain only digits.", "phone_characters")
    if digits.startswith("00"):
        value, digits = "+" + digits[2:], digits[2:]
    region = None
    value = re.sub(r"[()\s]", "", value)
    if digits.startswith(SAID_WITHOUT_PLUS):  # an American 380... number needs its +1
        value = "+" + digits
    if not value.startswith("+"):
        if not country_code:
            # Without it the CRM silently assumes the country of the previous number.
            raise BadValue(
                "number",
                "There is no + with the country code. If the user has said the code or the country, "
                "send the number again with + and the code. Otherwise ask which country it is.",
                "phone_country",
            )
        region = phonenumbers.region_code_for_country_code(int(country_code.lstrip("+")))
    if country_code == "+1" and region and digits.startswith("0"):
        raise BadValue(
            "number",
            "American numbers do not begin with 0, so it is a number of another country. Ask which "
            "one, then send the number with + and the code of that country.",
            "phone_country",
        )
    try:
        number = phonenumbers.parse(digits if region else "+" + digits, region)
    except phonenumbers.NumberParseException as e:
        if e.error_type == e.INVALID_COUNTRY_CODE:
            text, problem = f"There is no country with the code +{digits[:3]}.", "phone_country"
        else:
            text, problem = f"The number has only {len(digits)} digits.", "phone_length"
        raise BadValue("number", text, problem) from e
    prefix = f"+{number.country_code}"
    if phonenumbers.is_valid_number(number):
        return _e164(number)
    national = phonenumbers.national_significant_number(number)
    local_zero = bool(region and digits.startswith("0"))
    if national.startswith("0") and _data(number.country_code).national_prefix == "0":
        national = national[1:]  # +380 067...: the zero of the local form is not counted
    said = len(national)
    mobile = _lengths(number.country_code, ("mobile",))
    possible = _lengths(number.country_code, ("mobile", "fixed_line"))
    mobile = mobile or possible
    if mobile and said not in mobile:
        shown = said, _spoken(mobile), prefix, f"after {prefix}"
        if local_zero:
            # People count the leading zero, too: 067 123 45 67 is ten digits for them.
            more = tuple(x + 1 for x in mobile)
            shown = said + 1, _spoken(more), "", "together with the first 0"
        got, expected, shown_prefix, where = shown
        many = "Too few" if said < min(mobile) else "Too many" if said > max(mobile) else "Wrong"
        text = f"{many} digits: {where} there must be {expected} digits, but there are {got}."
        if region and said > max(mobile):
            text += " If it is a number of another country, ask which one and send it with +."
        details = {"prefix": shown_prefix, "expected": expected, "got": got}
        details["unfinished"] = said < min(mobile)
        error = BadValue("number", text, "phone_length", **details)
        if said in possible:
            error.possible = _e164(number)
        raise error
    error = BadValue(
        "number",
        f"The number of digits is right, but {prefix} has no numbers that begin like this. "
        "A digit in the operator or area code may be wrong.",
        "phone_code",
        prefix=prefix,
    )
    error.possible = _e164(number)
    raise error


def _e164(number) -> str:
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def phone_in_groups(value: str) -> str:
    """+380671234567 -> +380 67 123 4567: a long row of digits is hard to check by ear."""
    try:
        number = phonenumbers.parse(value)
    except phonenumbers.NumberParseException:
        return value
    text = phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    return text.replace("-", " ")


_KNOWN = (
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com",
    "ymail.com", "icloud.com", "proton.me", "protonmail.com", "aol.com", "gmx.com", "gmx.de",
    "mail.com", "email.com", "emails.com", "cloud.com", "protonmail.ch", "examples.com", "zoho.com", "ukr.net", "i.ua", "meta.ua", "example.com",
)  # fmt: skip


_MEANT = {
    "ykr.net": "ukr.net", "ukr.ua": "ukr.net", "ukrnet.com": "ukr.net", "ukrnet.ua": "ukr.net",
    "gmail.ua": "gmail.com", "gmail.com.ua": "gmail.com", "gmail.net": "gmail.com",
}  # fmt: skip
_NO_SUCH_ENDING = {"con", "cmo", "ocm", "comm", "cim", "vom", "nte", "ner"}


def similar_domain(email: str) -> str:
    """The popular domain that was probably meant: gmial.com -> gmail.com."""
    domain = email.rsplit("@", 1)[-1]
    if domain in _KNOWN:
        return ""
    if domain in _MEANT:
        return _MEANT[domain]
    close = difflib.get_close_matches(domain, [d for d in _KNOWN if len(d) > 6], 1, 0.86)
    return close[0] if close else ""


def clean_email(value: str) -> str:
    value = value.lower()
    # The model sometimes writes the words as they were said.
    value = re.sub(r"\s+dot\s+", ".", value)
    value = re.sub(r"\s+underscore\s+", "_", re.sub(r"\s+(?:dash|hyphen)\s+", "-", value))
    if "@" not in value:
        value = re.sub(r"\s+at\s+", "@", value)
    if "@" not in value:
        value = re.sub(r"\s*(?:равлик|собачка|собака)\s*", "@", value, count=1)
    value = re.sub(r"\s+", "", value)
    name, at, domain = value.partition("@")
    ending = domain.rsplit(".", 1)[-1]
    checks = (
        (not at, "There is no @ sign.", "email_at"),
        ("@" in domain, "There is more than one @ sign.", "email_at"),
        (not name, "There is nothing before the @ sign.", "email_name"),
        (not domain, "There is nothing after the @ sign.", "email_domain"),
        (
            not value.isascii(),
            "An email address has Latin letters only. If you know "
            "the spelling, write it in Latin letters yourself, otherwise ask about that part.",
            "email_characters",
        ),
        (
            "." not in domain,
            f"The ending after {domain} is missing, for example .com or .ua.",
            "email_ending",
        ),
        (
            ".." in value or name[:1] == "." or name[-1:] == "." or domain[:1] == ".",
            "A dot is in the wrong place.",
            "email_dot",
        ),
        (
            not re.fullmatch(r"[a-z]{2,24}|xn--[a-z0-9-]+", ending) or ending in _NO_SUCH_ENDING,
            f"The ending .{ending} does not exist.",
            "email_ending",
        ),
        (
            not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}", name)
            or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9-]+", domain),
            "There is a character that an email address cannot have.",
            "email_characters",
        ),
    )
    for wrong, text, problem in checks:
        if wrong:
            raise BadValue("address", text, problem)
    if re.search(r"ravl[iy]k|soba(?:ka|chka)", domain):
        error = BadValue(
            "address",
            "The words равлик and собака mean the @ sign, they are not a part of the address. "
            "Put @ there and use only the domain that was said after it.",
            "email_at",
        )
        error.possible = value
        raise error
    return value
