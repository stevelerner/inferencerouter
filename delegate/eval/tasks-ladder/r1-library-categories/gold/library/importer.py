"""Bulk book import from CSV with header isbn,title,author,year,copies,category (copies optional, default 1;
category optional, default adult)."""
import csv
from pathlib import Path

from . import validation
from .errors import LibraryError
from .models import Book


def import_books(store, path, today):
    """Add every valid row; rows with problems are skipped and reported as "line N: message". An isbn already in the
    store or earlier in the file is a problem. Saves once at the end. Returns (added count, problems)."""
    added, problems, seen = 0, [], set()
    with Path(path).open(newline="") as f:
        reader = csv.DictReader(f)
        missing = {"isbn", "title", "author", "year"} - set(reader.fieldnames or [])
        if missing:
            raise LibraryError(f"{path}: missing columns {', '.join(sorted(missing))}")
        for line, row in enumerate(reader, start=2):
            try:
                isbn = validation.normalize_isbn(row["isbn"] or "")
                if isbn in store.books or isbn in seen:
                    raise LibraryError(f"duplicate isbn {isbn}")
                year_text = (row["year"] or "").strip()
                if not year_text.isascii() or not year_text.isdigit():
                    raise LibraryError(f"bad year {year_text!r}")
                copies_text = (row.get("copies") or "1").strip()
                if not copies_text.isascii() or not copies_text.isdigit():
                    raise LibraryError(f"bad copies {copies_text!r}")
                book = Book(isbn, validation.clean_text(row["title"] or "", "title"),
                            validation.clean_text(row["author"] or "", "author"),
                            validation.check_year(int(year_text), today),
                            validation.check_count(int(copies_text), "copies", 1),
                            category=validation.check_category((row.get("category") or "").strip() or "adult"))
            except LibraryError as e:
                problems.append(f"line {line}: {e}")
                continue
            seen.add(isbn)
            store.books[isbn] = book
            added += 1
    store.save()
    return added, problems
