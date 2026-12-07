"""Books: adding, changing copies, tagging, removing, searching and availability."""
from . import validation
from .errors import LibraryError
from .models import Book


def add_book(store, isbn, title, author, year, copies, today, category="adult"):
    isbn = validation.normalize_isbn(isbn)
    if isbn in store.books:
        raise LibraryError(f"book {isbn} already exists")
    book = Book(isbn, validation.clean_text(title, "title"), validation.clean_text(author, "author"),
                validation.check_year(year, today), validation.check_count(copies, "copies", 1),
                category=validation.check_category(category))
    store.books[isbn] = book
    store.save()
    return book


def set_copies(store, isbn, copies):
    """Change how many copies the library owns. It cannot drop below the copies now on loan."""
    book = store.book(isbn)
    validation.check_count(copies, "copies", 0)
    out = len(store.open_loans(isbn=isbn))
    if copies < out:
        raise LibraryError(f"{out} copies of {isbn} are on loan")
    book.copies = copies
    store.save()
    return book


def set_category(store, isbn, category):
    """Change a book's category. A book with copies on loan cannot become reference."""
    book = store.book(isbn)
    category = validation.check_category(category)
    if category == "reference" and store.open_loans(isbn=isbn):
        raise LibraryError(f"book {isbn} is on loan")
    book.category = category
    store.save()
    return book


def remove_book(store, isbn):
    """Remove a book that has no open loans. Its past loans stay in the history."""
    store.book(isbn)
    if store.open_loans(isbn=isbn):
        raise LibraryError(f"book {isbn} is on loan")
    del store.books[isbn]
    store.save()


def tag(store, isbn, *tags):
    book = store.book(isbn)
    for t in tags:
        t = validation.clean_text(t, "tag", 40).lower()
        if t not in book.tags:
            book.tags.append(t)
    book.tags.sort()
    store.save()
    return book


def untag(store, isbn, tag_name):
    book = store.book(isbn)
    t = tag_name.strip().lower()
    if t not in book.tags:
        raise LibraryError(f"book {isbn} has no tag {t}")
    book.tags.remove(t)
    store.save()
    return book


def on_loan(store, isbn):
    return len(store.open_loans(isbn=isbn))


def available(store, isbn):
    """Copies on the shelf that can be lent now."""
    return store.book(isbn).copies - on_loan(store, isbn)


def search(store, text="", field="any", tag_name=None, category=None):
    """Books whose title/author (field "title", "author" or "any") contains text, ignoring case, optionally with a tag
    and/or of one category; sorted by title then isbn."""
    if field not in ("title", "author", "any"):
        raise LibraryError(f"bad search field {field!r}")
    if category is not None:
        category = validation.check_category(category)
    needle = " ".join(text.split()).lower()
    found = []
    for b in store.books.values():
        hay = {"title": b.title, "author": b.author, "any": b.title + "\n" + b.author}[field].lower()
        if needle in hay and (tag_name is None or tag_name.lower() in b.tags) and category in (None, b.category):
            found.append(b)
    return sorted(found, key=lambda b: (b.title.lower(), b.isbn))
