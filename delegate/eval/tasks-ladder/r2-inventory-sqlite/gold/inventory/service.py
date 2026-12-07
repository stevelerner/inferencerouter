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
    store.record("receive", sku, qty)
    store.save()


def ship(store, sku, qty, order=None):
    item = _get(store, sku)
    _positive(qty)
    if order is None:
        if qty > item.available:
            raise StockError(f"only {item.available} available")
    else:
        held = item.reserved.get(order, 0)
        if qty > held:
            raise StockError(f"order {order} has only {held} reserved")
        if qty == held:
            del item.reserved[order]
        else:
            item.reserved[order] = held - qty
    item.on_hand -= qty
    store.record("ship", sku, qty, order)
    store.save()


def reserve(store, sku, order, qty):
    item = _get(store, sku)
    _positive(qty)
    if qty > item.available:
        raise StockError(f"only {item.available} available")
    item.reserved[order] = item.reserved.get(order, 0) + qty
    store.record("reserve", sku, qty, order)
    store.save()


def release(store, sku, order):
    item = _get(store, sku)
    if order not in item.reserved:
        raise StockError(f"no reservation for {order}")
    store.record("release", sku, item.reserved.pop(order), order)
    store.save()


def _positive(qty):
    if qty <= 0:
        raise StockError("qty must be positive")


def _get(store, sku):
    try:
        return store.items[sku]
    except KeyError:
        raise StockError(f"unknown sku {sku}") from None
