# Modular Inventory API

A clean-room portfolio demonstration of layered software architecture, secure-by-default local configuration, and regression testing. All example inventory is fictional. It is not a production system.

## Run locally

Use a patched Python 3.11 or 3.12 installation, which includes SQLite. No third-party packages are needed. In a private operator-owned directory, run:

```sh
export INVENTORY_READER_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export INVENTORY_EDITOR_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3 -m inventory_api
```

From another local terminal with the same environment variables provisioned securely (do not paste tokens into source or share them), use the API. For example, the following Python client sends a fictional item without putting the token in a command-line argument:

```python
import os, json, urllib.request
data = json.dumps({"sku":"W-001","name":"Example washer","quantity":12}).encode()
request = urllib.request.Request("http://127.0.0.1:8080/items", data=data, headers={
    "Content-Type": "application/json",
    "Authorization": "Bearer " + os.environ["INVENTORY_EDITOR_TOKEN"]
})
with urllib.request.urlopen(request, timeout=5) as response:
    print(response.read().decode())
```

| Method | Route | Role | Body |
|---|---|---|---|
| GET | /items | reader, editor | none |
| GET | /items/{sku} | reader, editor | none |
| POST | /items | editor | sku, name, quantity |
| PATCH | /items/{sku} | editor | quantity, version |

The Host header must be exactly `127.0.0.1:<actual-port>` (not localhost); ordinary HTTP clients set this automatically from the URL. Only exact origin-form routes are accepted, without query strings or encoded characters. Updates use optimistic versions: a stale version returns HTTP 409. The API deliberately omits deletion, dynamic search, and multi-tenant data to minimize scope. A 1,000-item local budget and 4 KB maximum body constrain resource use.

## Design and proof

- [Architecture and module-change regression](docs/ARCHITECTURE.md)
- [ADR-001](docs/ADR-001.md)
- [Security posture, limitations, and threat model](SECURITY.md)

Run all tests: `python3 -m unittest discover -v`.

The source includes domain rules, application repository port, SQLite adapter and explicit migration, HTTP adapter, and composition root. It intentionally avoids attributing production experience or deployed usage to this sample.
