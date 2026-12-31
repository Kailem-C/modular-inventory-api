"""Inventory invariants: no database or HTTP dependencies."""
from dataclasses import dataclass
import re

SKU = re.compile(r"[A-Z0-9][A-Z0-9-]{0,31}", re.ASCII)
MAX_QUANTITY = 1_000_000


class InvalidInput(Exception):
    pass


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


@dataclass(frozen=True)
class Item:
    sku: str
    name: str
    quantity: int
    version: int


def valid_sku(value):
    if not isinstance(value, str) or not SKU.fullmatch(value):
        raise InvalidInput()
    return value


def create_fields(data):
    if not isinstance(data, dict) or data.keys() != {"sku", "name", "quantity"}:
        raise InvalidInput()
    sku = valid_sku(data["sku"])
    name = data["name"]
    if (not isinstance(name, str) or not 1 <= len(name) <= 100
            or not name.strip() or not name.isprintable()):
        raise InvalidInput()
    return sku, name, quantity(data["quantity"])


def quantity(value):
    if type(value) is not int or not 0 <= value <= MAX_QUANTITY:
        raise InvalidInput()
    return value


def update_fields(data):
    if not isinstance(data, dict) or data.keys() != {"quantity", "version"}:
        raise InvalidInput()
    version = data["version"]
    if type(version) is not int or not 1 <= version < 2**63 - 1:
        raise InvalidInput()
    return quantity(data["quantity"]), version
