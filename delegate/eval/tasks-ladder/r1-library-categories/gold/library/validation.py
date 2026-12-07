"""Input checks shared by the catalog, members and the importer."""
import re

from .errors import LibraryError

MEMBER_ID = re.compile(r"M[0-9]{4}")


def normalize_isbn(text):
    """Strip spaces and hyphens and upper-case a trailing x. Returns the bare ISBN-10 or ISBN-13 text after checking
    its check digit; anything else raises LibraryError."""
    if not isinstance(text, str):
        raise LibraryError(f"bad isbn {text!r}")
    s = text.replace("-", "").replace(" ", "").upper()
    if re.fullmatch(r"[0-9]{9}[0-9X]", s):
        total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(s))
        if total % 11 == 0:
            return s
    elif re.fullmatch(r"[0-9]{13}", s):
        total = sum((1 if i % 2 == 0 else 3) * int(c) for i, c in enumerate(s))
        if total % 10 == 0:
            return s
    raise LibraryError(f"bad isbn {text!r}")


def clean_text(text, what, max_len=200):
    """Collapse runs of whitespace, strip, and refuse empty or overlong text."""
    if not isinstance(text, str):
        raise LibraryError(f"bad {what}")
    s = " ".join(text.split())
    if not s:
        raise LibraryError(f"{what} is empty")
    if len(s) > max_len:
        raise LibraryError(f"{what} is longer than {max_len} characters")
    return s


def check_email(text):
    """A plain address: one @, something before it, a dot somewhere after it, no spaces. Returned lower-cased."""
    if not isinstance(text, str) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text.strip()):
        raise LibraryError(f"bad email {text!r}")
    return text.strip().lower()


def check_year(year, today):
    if not isinstance(year, int) or isinstance(year, bool) or not 1450 <= year <= today.year + 1:
        raise LibraryError(f"bad year {year!r}")
    return year


def check_count(n, what, minimum=0):
    if not isinstance(n, int) or isinstance(n, bool) or n < minimum:
        raise LibraryError(f"{what} must be a whole number of at least {minimum}")
    return n


CATEGORIES = ("adult", "children", "reference")


def check_category(text):
    """One of CATEGORIES, ignoring case and surrounding whitespace; returned lower-case."""
    c = text.strip().lower() if isinstance(text, str) else None
    if c not in CATEGORIES:
        raise LibraryError(f"bad category {text!r}; use one of {', '.join(CATEGORIES)}")
    return c


def check_member_id(text):
    if not isinstance(text, str) or not MEMBER_ID.fullmatch(text):
        raise LibraryError(f"bad member id {text!r}")
    return text
