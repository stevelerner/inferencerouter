"""Plain-text tables for the reports."""


def table(headers, rows, align=None):
    """Columns as wide as their widest cell, separated by two spaces; align is a string of "l"/"r" per column
    (default all "l"). Trailing spaces are stripped from each line."""
    align = align or "l" * len(headers)
    cells = [[str(c) for c in r] for r in [headers, *rows]]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    out = []
    for r in cells:
        parts = [c.rjust(w) if a == "r" else c.ljust(w) for c, w, a in zip(r, widths, align)]
        out.append("  ".join(parts).rstrip())
    return "\n".join(out)


def heading(text):
    return f"{text}\n{'=' * len(text)}"


def shorten(text, width):
    """Cut text to width characters, ending in "..." when cut."""
    return text if len(text) <= width else text[:max(width - 3, 0)] + "..."
