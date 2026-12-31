"""Application boundary. Persistence is supplied through a narrow port."""
from typing import Protocol
from .domain import Item, create_fields, update_fields, valid_sku


class Repository(Protocol):
    def create(self, sku: str, name: str, quantity: int) -> Item: ...
    def get(self, sku: str) -> Item: ...
    def list(self) -> list[Item]: ...
    def update(self, sku: str, quantity: int, version: int) -> Item: ...


class InventoryService:
    def __init__(self, repository: Repository):
        self.repository = repository

    def create(self, data):
        return self.repository.create(*create_fields(data))

    def get(self, sku):
        return self.repository.get(valid_sku(sku))

    def list(self):
        return self.repository.list()

    def update(self, sku, data):
        return self.repository.update(valid_sku(sku), *update_fields(data))
