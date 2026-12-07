import argparse
import sys

from . import receipt
from .cart import Cart, ShopError


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shop")
    ap.add_argument("--rate", default="0")
    ap.add_argument("items", nargs="+", help="sku=qty")
    a = ap.parse_args(argv)
    cart = Cart()
    try:
        for item in a.items:
            sku, _, qty = item.partition("=")
            if not qty.isdigit():
                raise ShopError(f"bad item {item}: use sku=qty")
            cart.add(sku, int(qty))
        print(receipt.render(cart, a.rate))
    except ShopError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
