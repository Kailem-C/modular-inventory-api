CREATE TABLE items (
    sku TEXT PRIMARY KEY NOT NULL CHECK(length(sku) BETWEEN 1 AND 32),
    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
    quantity INTEGER NOT NULL CHECK(typeof(quantity) = 'integer' AND quantity BETWEEN 0 AND 1000000),
    version INTEGER NOT NULL DEFAULT 1 CHECK(typeof(version) = 'integer' AND version >= 1)
);
