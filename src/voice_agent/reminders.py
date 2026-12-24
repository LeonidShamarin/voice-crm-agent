# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Dates of reminders. The model works out the date, this code compares it with what was said."""

import re
from datetime import date, datetime, timedelta

MAX_DAYS = 2 * 366
EARLY, LATE = "07:00", "21:30"  # "at five" is hardly five in the morning
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DAYS_UK = (
    "понеділок понеділка", "вівторок вівторка", "середа середу середи", "четвер четверга",
    "п'ятниця п'ятницю п'ятниці пятниця пятницю пятниці", "субота суботу суботи", "неділя неділю неділі",
)  # fmt: skip
MONTHS = (
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December",
)  # fmt: skip
_WORDS = {w: i for i, d in enumerate(DAYS) for w in (d.lower(), d.lower() + "s")} | {
    w: i for i, forms in enumerate(DAYS_UK) for w in forms.split()
}
_SHIFT = {
    "day after tomorrow": 2, "tomorrow": 1, "today": 0, "tonight": 0,
    "післязавтра": 2, "завтра": 1, "сьогодні": 0,
}  # fmt: skip
_NAMED = re.compile(rf"(?<!\w)(?:{'|'.join([*_SHIFT, *_WORDS])})(?!\w)")
_ORDINALS = (
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth "
    "fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth thirtieth"
).replace(" ", "|")
_ORDINALS_UK = (
    "перш|друг|трет|четверт|п'ят|шост|сьом|восьм|дев'ят|десят|одинадцят|дванадцят|тринадцят|"
    "чотирнадцят|п'ятнадцят|шістнадцят|сімнадцят|вісімнадцят|дев'ятнадцят|двадцят|тридцят"
)
# A date in the calendar: "the 20th", "5 January", "in a week", "двадцяте", "за тиждень".
_CALENDAR = re.compile(
    rf"\d+(?:st|nd|rd|th)\b|\d{{1,2}}[./]\d{{1,2}}\b|\d+-?(?:го|е|те)(?!\w)|\b(?:{_ORDINALS})\b"
    r"|\b(?:weeks?|fortnight|months?|years?|days|weekend|christmas)\b|\b(?:"
    + "|".join(m.lower() for m in MONTHS if m != "May")
    + r")\b|\bmay (?=\d|the)|(?<=\d )may\b|(?<=of )may\b"
    rf"|(?<!\w)(?:{_ORDINALS_UK})(?:е|є|ого|ього)(?!\w)"
    r"|(?<!\w)(?:тиж(?!д)\w*|тижд\w*|місяц\w*|рік|року|днів|дні|вихідн\w*|(?:січ|лют|берез|квіт|трав|"
    r"черв|лип|серп|верес|жовт|листопад|груд)(?:ень|ний|ня|ого|а|ні))(?!\w)"
)
# "In two hours" and "this evening" name a day, too, but only today.
_SOON = re.compile(
    r"\b(?:hours?|minutes?|this (?:morning|afternoon|evening)|noon|later today)\b"
    r"|(?<!\w)(?:годин[иу]|годину|хвилин\w*|півгодини|вранці|ввечері|увечері|вдень)(?!\w)"
)
_MORNING = re.compile(
    r"\bmorning\b|(?<!i )\bam\b|a\.m|\bnight\b|(?<!\w)(?:ранку|вранці|зранку|ночі)(?!\w)"
)
_EVENING = re.compile(
    r"\b(?:evening|night|tonight|pm)\b|p\.m|\d ?pm\b|(?<!\w)(?:вечора|ввечері|увечері|ночі)(?!\w)"
)
_HOURS = "twelve one two three four five six seven eight nine ten eleven".split()
_HOURS_UK = (
    "дванадцятій першій другій третій четвертій п'ятій шостій сьомій восьмій дев'ятій десятій "
    "одинадцятій"
).split()
_MONTHS_UK = (
    "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня"
).split()


class BadTime(ValueError):
    def __init__(self, text: str, problem: str):
        super().__init__(text)
        self.details = {"problem": problem}


def _plain(text: str) -> str:
    return text.lower().replace("’", "'").replace("ʼ", "'")


def in_words(day: str) -> str:
    """2027-01-05 is "Tuesday, 5 January 2027": the weekday helps the user to notice a mistake."""
    d = date.fromisoformat(day)
    return f"{DAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]} {d.year}"


def when_words(day: str, clock: str, today: date) -> str:
    """The words with which the user may repeat this day and time inside a yes.

    Any other hour or day must stay unknown: "yes, at four" is a correction.
    """
    d = date.fromisoformat(day)
    ending = {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10 if d.day not in (11, 12, 13) else 0, "th")
    words = [DAYS[d.weekday()], DAYS_UK[d.weekday()], f"{d.day}{ending}", MONTHS[d.month - 1]]
    words.append(_MONTHS_UK[d.month - 1])
    words += [w for w, n in _SHIFT.items() if " " not in w and (d - today).days == n]
    if clock:
        hour, minute = int(clock[:2]), clock[3:]
        words += [clock, f"{hour % 12 or 12}:{minute}", "in"]
        if minute == "00":
            words += [str(hour), str(hour % 12 or 12), _HOURS[hour % 12], _HOURS_UK[hour % 12]]
            words += ["o'clock", "годині"]
        words.append(
            "morning ранку" if hour < 12 else "afternoon дня" if hour < 17 else "evening вечора"
        )
    return " ".join(words)


def date_was_said(heard: str) -> bool:
    heard = _plain(heard)
    return any(x.search(heard) for x in (_NAMED, _CALENDAR, _SOON))


def hour_is_clear(clock: str, heard: str) -> bool:
    """ "Six in the morning" needs no question about the morning."""
    if EARLY <= clock <= LATE:
        return True
    return bool((_MORNING if clock < EARLY else _EVENING).search(_plain(heard)))


def other_day(day: str, heard: str, today: date) -> str:
    """The day the user named, if the date is none of the named ones. "Friday" is any Friday."""
    heard = _plain(heard)
    named = _NAMED.findall(heard)
    if not named or _CALENDAR.search(heard):
        return ""  # "Friday the 14th", "a week from today": the read-back will show it
    chosen, meant = date.fromisoformat(day), today
    for word in named:
        if word in _SHIFT:
            meant = today + timedelta(days=_SHIFT[word])
        else:
            if _WORDS[word] == chosen.weekday():
                return ""
            meant = today + timedelta(days=(_WORDS[word] - today.weekday()) % 7 or 7)
        if meant == chosen:
            return ""
    return meant.isoformat()


def calendar(today: date) -> str:
    """The days ahead, so that the model does not have to count them."""
    days = [today + timedelta(days=n) for n in range(15)]
    named = [f"{DAYS[d.weekday()]} {d.isoformat()}" for d in days]
    return f"today is {named[0]}, tomorrow is {named[1]}, then " + ", ".join(named[2:])


def clean_when(day: str, clock: str, now: datetime) -> tuple[str, str]:
    """Normal forms of the date and the time. Raises BadTime with advice for the agent."""
    try:
        chosen = date.fromisoformat(day.strip())
    except ValueError:
        raise BadTime("The date must be a real one, as YYYY-MM-DD.", "reminder_date") from None
    clock = clock.strip()
    if clock:
        if not (m := re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", clock)) or not (
            int(m[1]) < 24 and int(m[2]) < 60
        ):
            raise BadTime("The time must be HH:MM, 24 hours.", "reminder_time")
        clock = f"{int(m[1]):02}:{m[2]}"
    past = chosen < now.date() or (
        bool(clock) and chosen == now.date() and clock <= now.strftime("%H:%M")
    )
    if past:
        raise BadTime(
            f"This is in the past, now it is {now:%H:%M}, {in_words(now.date().isoformat())}. "
            "Ask which day and time was meant.",
            "reminder_past",
        )
    if (chosen - now.date()).days > MAX_DAYS:
        raise BadTime("This is more than two years ahead. Ask for the date again.", "reminder_far")
    return chosen.isoformat(), clock
