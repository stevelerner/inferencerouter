from .models import Item


class StockError(ValueError):
    pass


def add_item(store, sku, name):
    if sku in store.items:
        raise StockError(f"duplicate sku {sku}")
    store.items[sku] = Item(sku, name)
    store.save()


def receive(store, sku, qty):
    item = _get(store, sku)
    _positive(qty)
    item.on_hand += qty
    store.save()


def ship(store, sku, qty):
    item = _get(store, sku)
    _positive(qty)
    if qty > item.on_hand:
        raise StockError(f"only {item.on_hand} on hand")
    item.on_hand -= qty
    store.save()


def _positive(qty):
    if qty <= 0:
        raise StockError("qty must be positive")


def _get(store, sku):
    try:
        return store.items[sku]
    except KeyError:
        raise StockError(f"unknown sku {sku}") from None
