"""Numbers for the monthly board report."""
import statistics

from . import dates


def loans_per_month(store):
    """{"YYYY-MM": loans started that month}, months in order."""
    counts = {}
    for l in store.loans.values():
        k = dates.month_key(l.start)
        counts[k] = counts.get(k, 0) + 1
    return dict(sorted(counts.items()))


def median_loan_days(store):
    """Median length in days of returned loans, or None when there are none."""
    lengths = [dates.days_between(l.start, l.returned) for l in store.loans.values() if l.returned]
    return statistics.median(lengths) if lengths else None


def late_share(store):
    """Share of returned loans that came back after their due date, 0.0-1.0 (0.0 when none returned)."""
    done = [l for l in store.loans.values() if l.returned]
    return sum(l.returned > l.due for l in done) / len(done) if done else 0.0


def loans_by_category(store):
    """{category: loans ever started} for categories with at least one loan, sorted by category. Loans of books no
    longer in the catalog are left out."""
    counts = {}
    for l in store.loans.values():
        if l.isbn in store.books:
            c = store.books[l.isbn].category
            counts[c] = counts.get(c, 0) + 1
    return dict(sorted(counts.items()))


def members_by_tier(store):
    counts = {}
    for m in store.members.values():
        if m.active:
            counts[m.tier] = counts.get(m.tier, 0) + 1
    return dict(sorted(counts.items()))
