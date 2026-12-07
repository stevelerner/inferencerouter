"""The one error type the library raises for anything a user did wrong (bad input, rules broken)."""


class LibraryError(ValueError):
    """Raised for invalid input or an action the library rules do not allow. The CLI prints it and exits 1."""
