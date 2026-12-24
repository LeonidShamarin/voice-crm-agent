"""Deterministic language rules. The model proposes, this code decides."""

import re

_YES = {
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "correct", "confirm", "confirmed", "save",
    "absolutely", "definitely", "perfect", "exactly", "alright", "fine", "create",
    "так", "ага", "угу", "добре", "гаразд", "зберігай", "зберігайте", "збережи", "збережіть",
    "зберегти", "зберігати", "зберігаємо", "записуй", "записуйте", "підтверджую", "правильно",
    "вірно", "окей", "точно", "звісно", "звичайно", "давай", "давайте",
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
    "want", "would", "like", "to", "right",
    "його", "її", "це", "цей", "все", "усе", "будь", "ласка", "дякую", "контакт", "запис", "дані",
    "правильні", "і", "й", "та", "можна", "можеш", "можете", "зараз", "я", "ну", "чудово", "супер",
    "додай", "додайте", "додавай", "створюй", "створюйте", "створи", "створіть",
}  # fmt: skip
_NEGATION = {"no", "not", "don't", "never", "ні", "не", "нет"}
_QUESTION = re.compile(r"(?:is|are|do (?:you|i|we)|does|can|could|should|shall|will|did|чи)\b")
_UNFINISHED = {"and", "but", "or", "і", "й", "та", "але", "або"}


def _words(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("ʼ", "'")
    return re.findall(r"[^\W_](?:[^\W_]|')*", text)


def has_objection(text: str, known: str = "") -> bool:
    """Is there any word that does not belong to a plain yes?

    `known` holds the values on the screen: "yes, save Anna Koval" is still a plain yes.
    """
    allowed = _YES | _FILLER | (set(_words(known)) - _NEGATION)
    return any(w not in allowed for w in _words(text))


def is_confirmation(text: str, known: str = "") -> bool:
    """True only for a clear yes. Any other word may be a correction, then the agent asks again."""
    words = _words(text)
    if not words or has_objection(text, known) or words[-1] in _UNFINISHED:
        return False
    plain = " ".join(words)
    # A question, or an echo of the agent's own "please confirm".
    if "?" in text or _QUESTION.match(plain) or plain.startswith("please confirm"):
        return False
    return any(w in _YES for w in words) or bool(_YES_PHRASE.search(plain))


_CLAIM = re.compile(
    r"\b(?:(?:is|was|been|it's|have|has|i've|successfully|now)\s+(?:\w+\s+){0,2}?"
    r"(?:saved|created|stored)|(?:saved|created) (?:the|your|a) (?:\w+\s+)?contact|all saved)\b"
    r"|(?<!\w)(?:збережено|створено|збережений|створений|зберіг|зберегла|створив|створила)(?!\w)",
    re.IGNORECASE,
)
_NOT_A_CLAIM = re.compile(
    r"\b(?:not|n't|nothing|never|isn't|hasn't|wasn't|before|once|until|if|when|after|already "
    r"exists|might)\b|(?<!\w)(?:не|нічого|ще|якщо|коли|після|щойно|буде|вже існує)(?!\w)",
    re.IGNORECASE,
)


_EARLIER = re.compile(r"\b(?:first|previous|earlier)\b|(?<!\w)(?:перш|попередн)", re.IGNORECASE)


def claims_saved(text: str, earlier: tuple[str, ...] = ()) -> bool:
    """Does the agent tell the user that the current contact has been saved?

    `earlier` holds the surnames saved before in this session: speaking about them is fine.
    """
    for sentence in re.split(r"(?<=[.!?])\s+", text.replace("’", "'")):
        if sentence.rstrip().endswith("?"):
            continue
        if earlier and (
            _EARLIER.search(sentence) or set(_words(" ".join(earlier))) & set(_words(sentence))
        ):
            continue
        if _CLAIM.search(sentence) and not _NOT_A_CLAIM.search(sentence):
            return True
    return False


_EMAIL = re.compile(r"^[^\s@,;<>\"']+@[^\s@,;<>\"']+\.[^\s@,;<>\"'.]{2,}$")


def clean_value(field: str, value: str) -> str:
    """Normalise a dictated value. Raises ValueError with advice for the agent."""
    value = re.sub(r"[\x00-\x1f\x7f]+", " ", value).strip()
    if not value:
        return ""
    if len(value) > 100:
        raise ValueError("The value is too long, 100 characters at most.")
    if field == "email":
        value = re.sub(r"\s+", "", value).lower()
        if not _EMAIL.match(value):
            raise ValueError(
                "This is not a complete email address. Ask the user to spell it letter by letter."
            )
    elif field == "phone":
        digits = re.sub(r"\D", "", value)
        if not 7 <= len(digits) <= 15 or re.search(r"[^\d\s()+.\-]", value):
            raise ValueError("This is not a full phone number. Ask for it with the country code.")
        if not value.startswith("+"):
            # Without it the CRM silently assumes the country of the previous number.
            raise ValueError("Add the country code, for example +12025550143.")
        value = "+" + digits
    else:
        value = re.sub(r"\s+", " ", value)
        if len(value) > 2 and value.isalpha() and value.isupper():
            value = value.capitalize()  # a name spelled aloud arrives as "FISHER"
    return value


_ENDINGS = {"com": ("ком", "кам"), "ua": ("юа", "уа", "ю ей"), "net": ("нет",), "org": ("орг",)}


def ending_was_said(email: str, heard: str) -> bool:
    """Speech models like to complete "anna at example" to "anna@example.com"."""
    ending = email.rsplit(".", 1)[-1]
    heard = heard.lower()
    letters = r"\W*".join(map(re.escape, ending))  # "com", "c o m", "c.o.m."
    return bool(re.search(rf"(?<![^\W_]){letters}(?![^\W_])", heard)) or any(
        x in heard for x in _ENDINGS.get(ending, ())
    )


def same_value(field: str, a: str, b: str) -> bool:
    if field == "phone":
        return re.sub(r"\D", "", a) == re.sub(r"\D", "", b)
    if field == "email":
        return a.strip().lower() == b.strip().lower()
    return " ".join(a.split()) == " ".join(b.split())
