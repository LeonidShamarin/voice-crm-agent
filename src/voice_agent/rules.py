# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Deterministic language rules. The model proposes, this code decides."""

import difflib
import re

from .contacts import clean_email, clean_phone

_YES = {
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "correct", "confirm", "confirmed", "save",
    "absolutely", "mhm", "definitely", "perfect", "exactly", "alright", "fine", "create",
    "так", "ага", "угу", "добре", "гаразд", "зберігай", "зберігайте", "збережи", "збережіть",
    "зберегти", "зберігати", "зберігаємо", "записуй", "записуйте", "підтверджую", "правильно",
    "вірно", "ок", "да", "окей", "згоден", "згодна", "згода", "agree", "agreed", "точно", "звісно", "звичайно", "давай", "давайте",
}  # fmt: skip
_YES_PHRASE = re.compile(
    r"\b(?:go ahead|go for it|(?:that's|that is) right|do it|of course|(?:looks|sounds|all|that's|it's) good|все так)\b"
)
# Words that may stand next to a yes without changing its meaning.
_FILLER = {
    "it", "that", "that's", "it's", "is", "are", "this", "please", "thank", "thanks", "you", "all",
    "the", "contact", "record", "data", "details", "now", "and", "i", "i'm", "we", "let's", "great",
    "good", "looks", "sounds", "everything", "go", "ahead", "for", "uh", "um", "oh", "ah", "do",
    "of", "course", "well", "so", "just", "can", "very", "much", "him", "her", "them", "add",
    "want", "would", "like", "to", "hmm", "mm", "huh", "me", "саме",
    "його", "її", "це", "цей", "все", "усе", "будь", "ласка", "дякую", "контакт", "запис", "дані",
    "правильні", "і", "й", "та", "можна", "можеш", "можете", "я", "ну", "чудово", "супер",
    "set", "remind", "on", "at", "нагадай", "нагадайте", "встанови", "встановіть", "у", "в", "на", "о",
    "reminder", "task", "changes", "update", "нагадування", "завдання", "постав", "поставте",
    "ем", "гм", "добрий", "додай", "додайте", "додавай", "створюй", "створюйте", "створи", "створіть",
}  # fmt: skip
_NEGATION = {"no", "not", "don't", "never", "ні", "не", "нет"}
_QUESTION = re.compile(r"(?:is|are|do (?:you|i|we)|does|can|could|should|shall|will|did|чи)\b")
_UNFINISHED = {
    "and", "but", "or", "so", "add", "to", "the", "i", "i'm", "we", "let's", "would", "like", "want",
    "on", "at", "у", "в", "на", "о", "remind", "set",
    "that's", "it's", "can", "just", "for", "very", "і", "й", "та", "але", "або", "я", "ну", "це",
}  # fmt: skip
# "Yes, the number is correct" is a yes. "Yes, the number..." is the beginning of a correction.
_FIELD_WORDS = {
    "name", "names", "last", "first", "surname", "email", "mail", "address", "phone", "number",
    "номер", "телефон", "телефону", "пошта", "адреса", "імейл", "прізвище", "ім'я",
}  # fmt: skip
_PLAIN_YES = {"yes", "yeah", "yep", "yup", "sure", "ok", "okay", "так", "ага", "угу", "ок", "добре"}
_RIGHT = {"right", "correct", "good", "fine", "правильно", "правильний", "правильна", "правильне",
          "вірно", "вірний", "вірна", "вірне", "вірні", "правильні"}  # fmt: skip
# "I'm fine, thanks", "correct it", "okay, is everything correct", "yes, that is", "okay, can you"
_NOT_A_YES = re.compile(
    r"\b(?:i'm|i am|we're) (?:fine|good|ok|okay)\b"
    r"|\bcorrect (?:it|the|this|that|him|her|them|contact|record|data|details|name|email|phone)\b"
    r"|\b(?:is|are) (?:everything|it|that|this|the|all)\b|\bcan you$|\bnow$(?<!save now)(?<!it now)"
    r"|^(?:please )?correct please$|^please correct$|\bthat is$"
)


# "Збережи зміни" is "save the changes", but "зміни" alone is "change it".
_SAVE_CHANGES = re.compile(r"(?<!\w)(збере\w*|зберіг\w*|зберіга\w*) (?:ці |всі |усі )?зміни(?!\w)")


def _words(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("ʼ", "'")
    text = _SAVE_CHANGES.sub(r"\1", text)
    return re.findall(r"\d{1,2}:\d{2}|[^\W_](?:[^\W_]|')*", text)


def has_objection(text: str, known: str = "", strict: bool = False) -> bool:
    """Is there any word that does not belong to a plain yes?

    `known` holds the values on the screen: "yes, save Anna Koval" is still a plain yes.
    `strict` also counts "the last name...": it may be the beginning of a correction.
    """
    allowed = (
        _YES
        | _FILLER
        | (set() if strict else _FIELD_WORDS)
        | _RIGHT
        | (set(_words(known)) - _NEGATION - _AGAINST)
    )
    return any(w not in allowed for w in _words(text))


_AGAINST = {"no", "nope", "not", "don't", "never", "wait", "stop", "wrong", "cancel",
            "ні", "не", "стій", "стоп", "зачекай", "зачекайте", "почекай", "почекайте",
            "неправильно", "невірно", "скасуй", "скасуйте",
            "nah", "but", "change", "incorrect", "instead", "fix", "edit", "remove", "replace",
            "але", "зміни", "змініть", "зміню", "виправ", "виправте", "заміни", "замініть", "замість",
            "прибери", "приберіть"}  # fmt: skip


def is_against(text: str, known: str = "") -> bool:
    """After "no, that is wrong" a later "okay" is not a yes to the same read-back.

    "The email is anna@..." is also a correction when the value is not the one on the screen.
    """
    words = set(_words(text))
    if "?" not in text and _FIELD_WORDS & words and has_objection(text, known):
        return True
    if "?" in text:  # "wait, what is the phone for?" is only a question
        words -= {"wait", "stop", "зачекай", "зачекайте", "почекай", "почекайте", "стій"}
    return bool(_AGAINST & words)


_AFFIRM = _PLAIN_YES | _RIGHT | {"exactly", "точно", "саме"}
_DIGITS = re.compile(
    r"\d|\b(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|ten|double|triple|\w+teen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)\b"
    r"|(?<!\w)(?:нуль|один|одна|два|дві|три|чотири|п'ять|шість|сім|вісім|дев'ять|десять|сто|двісті|"
    r"сорок|\w+надцять|\w+дцять|\w+десят|дев'яносто|\w+ста|\w+сот)(?!\w)",
    re.IGNORECASE,
)


def affirms(text: str) -> bool:
    return bool(_AFFIRM & set(_words(text)))


def has_digits(text: str) -> bool:
    return bool(_DIGITS.search(text.replace("’", "'").replace("ʼ", "'")))


def is_confirmation(text: str, known: str = "") -> bool:
    """True only for a clear yes. Any other word may be a correction, then the agent asks again."""
    words = _words(text)
    if not words or has_objection(text, known) or words[-1] in _UNFINISHED:
        return False
    plain = " ".join(words)
    # A question, or an echo of the agent's own "please confirm".
    if "?" in text or _QUESTION.match(plain) or plain.startswith("please confirm"):
        return False
    if _NOT_A_YES.search(plain):
        return False
    if _FIELD_WORDS & set(words):
        return words[0] in _PLAIN_YES and words[-1] in _RIGHT
    if plain in ("uh huh", "mm hmm", "mm hm"):
        return True
    return any(w in _YES for w in words) or bool(_YES_PHRASE.search(plain))


def letters(text: str) -> str:
    return "".join(re.findall(r"[^\W\d_]", text)).lower()


_LETTER_RUN = re.compile(r"(?<!\w)(?:[^\W\d_][\s,.\-]+){2,}[^\W\d_](?!\w)")
_EMAIL_NEXT = re.compile(r"[\s,.]*(?:@|(?:at|dot|underscore|dash|на|крапка|собака|равлик)\b)", re.I)


def spelled(text: str, value: str, other: str = "") -> str:
    """The word the user spelled letter by letter, if it is almost `value` but not quite.

    Only letters are compared: nobody spells the apostrophe of O'Brien. A shorter piece is no
    proof ("M, I, double L, E, R", or letters lost by the recognition), and so are the letters of the `other` name or of an email.
    """
    value = letters(value)
    for run in reversed(list(_LETTER_RUN.finditer(text))):
        word = letters(run.group())
        if word == letters(other) or _EMAIL_NEXT.match(text, run.end()):
            continue
        if value and (value in word or word in value or len(word) < len(value) - 1):
            return ""
        if difflib.SequenceMatcher(None, word, value).ratio() >= 0.6:
            return word.capitalize()
    return ""


# "The phone number is saved" is about one field of the form, not about the contact.
_ONE_FIELD = re.compile(
    r"\b(?:number|phone|email|address|name|surname)\b|(?<!\w)(?:номер|телефон|пошт|адрес|ім.я|прізвищ)",
    re.IGNORECASE,
)
_CONTACT = re.compile(
    r"\b(?:contact|record)|(?<!\w)(?:контакт|запис)|\b(?:reminder|task|changes)\b|(?<!\w)(?:нагадуван|завдан|зміни)",
    re.IGNORECASE,
)
_CLAIM = re.compile(
    r"\b(?:(?:is|are|was|were|been|it's|have|has|i've|successfully|now)\s+(?:\w+\s+){0,2}?"
    r"(?:saved|created|stored)|contact (?:is|was|has been) (?:now )?added|(?:saved|created) (?:the|your|a) (?:\w+\s+)?contact|all saved)\b"
    r"|^saved(?=[.!]|$)|\bcontact saved\b|\bi (?:just |have |'ve )?(?:saved|added) (?:it|him|her|the contact|your contact)\b"
    r"|\bi've (?:just )?(?:saved|added) (?:it|him|her|the contact|your contact)\b"
    r"|\badded (?:\w+ ){1,3}to (?:the |your )?(?:crm|contacts)\b"
    r"|\b(?:contact|record)(?: is| was| has been)(?: now| successfully)? (?:updated|changed)\b"
    r"|\breminder(?: [^.?!,]{1,60}?)?(?: is| was| has been|'s)(?: now| all)? (?:set|added|saved|created|scheduled)\b|\bi(?:'ve| have)? (?:set|scheduled|added) (?:the|your|a) reminder\b"
    r"|\bi(?:'ve| have)? updated the contact\b"
    r"|(?<!\w)(?:контакт (?:успішно |вже )?(?:оновлено|змінено)|нагадування (?:успішно |вже )?(?:поставлено|встановлено|додано)|оновила контакт|поставила нагадування)(?!\w)"
    r"|(?<!\w)(?:контакт (?:успішно |вже )?додано|збережено|створено|збережений|створений|зберіг|зберегла|створив|створила)(?!\w)",
    re.IGNORECASE,
)
_NOT_A_CLAIM = re.compile(
    r"\b(?:not|n't|nothing|never|isn't|hasn't|wasn't|before|once|until|if|when|after|already "
    r"exists|might)\b|(?<!\w)(?:не|нічого|ще|якщо|коли|після|щойно|буде|вже існує)(?!\w)",
    re.IGNORECASE,
)


_EARLIER = re.compile(
    r"\b(?:first(?! name)|previous|earlier)\b|(?<!\w)(?:перш|попередн)", re.IGNORECASE
)


def claims_saved(text: str, earlier: tuple[str, ...] = ()) -> bool:
    """Does the agent tell the user that the current contact has been saved?

    `earlier` holds the surnames saved before in this session: speaking about them is fine.
    """
    for sentence in re.split(r"(?<=[.!?])\s+", text.replace("’", "'")):
        if sentence.rstrip().endswith("?"):  # "It is saved, shall we go on?" is still a claim
            sentence = sentence.rpartition(",")[0]
        if earlier and (
            _EARLIER.search(sentence) or set(_words(" ".join(earlier))) & set(_words(sentence))
        ):
            continue
        if _ONE_FIELD.search(sentence) and not _CONTACT.search(sentence):
            continue
        if _CLAIM.search(sentence) and not _NOT_A_CLAIM.search(sentence):
            return True
    return False


def clean_value(field: str, value: str, country_code: str = "") -> str:
    """Normalise a dictated value. Raises ValueError with advice for the agent."""
    value = re.sub(r"[\x00-\x1f\x7f]+", " ", value).strip()
    if not value:
        return ""
    limit = 500 if field == "note" else 100
    if len(value) > limit:
        raise ValueError(f"The value is too long, {limit} characters at most.")
    if field == "email":
        value = clean_email(value)
    elif field == "phone":
        value = clean_phone(value, country_code)
    else:
        value = re.sub(r"\s+", " ", value)
        if field != "note" and len(value) > 2 and value.isalpha() and value.isupper():
            value = value.capitalize()  # a name spelled aloud arrives as "FISHER"
    return value


_ENDINGS = {
    "com": ("ком", "кам"),
    "ua": ("юа", "уа", "ю ей", "ю а"),
    "shop": ("шоп",),
    "info": ("інфо",),
    "net": ("нет",),
    "org": ("орг",),
}


def ending_was_said(email: str, heard: str) -> bool:
    """Speech models like to complete "anna at example" to "anna@example.com"."""
    ending = email.rsplit(".", 1)[-1]
    heard = heard.lower()
    letters = r"\W*".join(map(re.escape, ending))  # "com", "c o m", "c.o.m."
    return bool(re.search(rf"(?<![^\W_]){letters}(?![^\W_])", heard)) or any(
        re.search(rf"(?<!\w){x}(?!\w)", heard) for x in _ENDINGS.get(ending, ())
    )


def same_value(field: str, a: str, b: str) -> bool:
    if field == "phone":
        return re.sub(r"\D", "", a) == re.sub(r"\D", "", b)
    if field == "email":
        return a.strip().lower() == b.strip().lower()
    return " ".join(a.split()) == " ".join(b.split())
