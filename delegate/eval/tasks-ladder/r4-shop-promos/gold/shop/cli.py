import argparse
import datetime
import sys

from . import receipt
from .cart import Cart, ShopError
from .codes import load_codes
from .promos import load_promos


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shop")
    ap.add_argument("--rate", default="0")
    ap.add_argument("--code")
    ap.add_argument("--codes", default="codes.json")
    ap.add_argument("--today")
    ap.add_argument("--promos")
    ap.add_argument("items", nargs="+", help="sku=qty")
    a = ap.parse_args(argv)
    cart = Cart()
    try:
        for item in a.items:
            sku, _, qty = item.partition("=")
            if not qty.isdigit():
                raise ShopError(f"bad item {item}: use sku=qty")
            cart.add(sku, int(qty))
        if a.code:
            today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
            cart.apply_code(a.code, load_codes(a.codes), today)
        promos = load_promos(a.promos) if a.promos else None
        print(receipt.render(cart, a.rate, promos))
    except ShopError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
