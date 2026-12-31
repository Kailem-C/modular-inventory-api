"""Regression: application behavior is independent of persistence implementation."""
import unittest
from inventory_api.domain import Item, InvalidInput
from inventory_api.service import InventoryService


class NewRepository:
    """A fictional alternate storage module implementing the same port."""
    def create(self, sku, name, quantity):
        return Item(sku, name, quantity, 1)

    def list(self):
        return [Item("N-1", "Demo gasket", 2, 1)]


class ModuleChangeTests(unittest.TestCase):
    def test_new_adapter_without_application_changes(self):
        service = InventoryService(NewRepository())
        self.assertEqual(service.create({"sku": "N-1", "name": "Demo gasket",
                                         "quantity": 2}), service.list()[0])
        with self.assertRaises(InvalidInput):
            service.create({"sku": "N-1", "name": "Demo gasket", "quantity": True})
