import re
from datetime import date, datetime


NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳʻʼ’'\- ]+$")


def validate_full_name(value: str) -> str | None:
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < 5 or len(cleaned.split()) < 2:
        return None
    if not NAME_RE.fullmatch(cleaned):
        return None
    return cleaned


def parse_birth_date(value: str) -> date | None:
    cleaned = value.strip().replace("/", ".").replace("-", ".")
    try:
        parsed = datetime.strptime(cleaned, "%d.%m.%Y").date()
    except ValueError:
        return None
    if parsed >= date.today() or parsed.year < 1900:
        return None
    return parsed


def normalize_phone(value: str) -> str | None:
    digits = re.sub(r"\D", "", value)
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) != 12 or not digits.startswith("998"):
        return None
    return "+" + digits
