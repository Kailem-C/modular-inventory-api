"""SQLite adapter. All external values are bound parameters."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from .domain import Item, Conflict, NotFound

MAX_ITEMS = 1000


class SqliteRepository:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=2)
        try:
            with db:
                yield db
        finally:
            db.close()

    def migrate(self):
        # The demo must have a single startup/migration operator.
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                sql = (Path(__file__).parent / "migrations" / "001_items.sql").read_text()
                db.execute(sql)
                db.execute("PRAGMA user_version = 1")
            elif version != 1:
                raise RuntimeError("Unsupported schema version")

    def create(self, sku, name, quantity):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM items").fetchone()[0] >= MAX_ITEMS:
                raise Conflict()
            try:
                db.execute("INSERT INTO items(sku,name,quantity) VALUES(?,?,?)",
                           (sku, name, quantity))
            except sqlite3.IntegrityError as exc:
                raise Conflict() from exc
            return Item(sku, name, quantity, 1)

    def get(self, sku):
        with self.connection() as db:
            row = db.execute("SELECT sku,name,quantity,version FROM items WHERE sku=?",
                             (sku,)).fetchone()
            if row is None:
                raise NotFound()
            return Item(*row)

    def list(self):
        with self.connection() as db:
            return [Item(*row) for row in db.execute(
                "SELECT sku,name,quantity,version FROM items ORDER BY sku LIMIT ?", (MAX_ITEMS,))]

    def update(self, sku, quantity, version):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("UPDATE items SET quantity=?, version=version+1 "
                                "WHERE sku=? AND version=?", (quantity, sku, version))
            row = db.execute("SELECT sku,name,quantity,version FROM items WHERE sku=?",
                             (sku,)).fetchone()
            if row is None:
                raise NotFound()
            if result.rowcount != 1:
                raise Conflict()
            return Item(*row)
