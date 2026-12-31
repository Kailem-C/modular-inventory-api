import argparse
import os
from pathlib import Path
from .auth import Authenticator
from .http import InventoryServer
from .service import InventoryService
from .storage import SqliteRepository


def main():
    parser = argparse.ArgumentParser(description="Local-only inventory API")
    parser.add_argument("--db", type=Path, default=Path("local-data/items.sqlite3"))
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    try:
        auth = Authenticator(os.environ)
    except ValueError as exc:
        parser.error(str(exc))
    # Intended for a private, operator-owned working directory.
    os.umask(0o077)
    args.db.parent.mkdir(parents=True, exist_ok=True)
    repository = SqliteRepository(args.db)
    repository.migrate()
    with InventoryServer(("127.0.0.1", args.port), InventoryService(repository), auth) as server:
        print("Local demo listening on http://127.0.0.1:" + str(server.server_port), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
