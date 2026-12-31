"""Role-bound, operator-provided tokens for a local demonstration only."""
import hashlib
import hmac
import re

TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}", re.ASCII)


class Authenticator:
    def __init__(self, environ):
        values = [environ.get("INVENTORY_READER_TOKEN", ""),
                  environ.get("INVENTORY_EDITOR_TOKEN", "")]
        if any(not TOKEN.fullmatch(v) for v in values) or values[0] == values[1]:
            raise ValueError("Distinct reader and editor tokens required; see README.")
        self._digests = tuple(hashlib.sha256(v.encode("ascii")).digest() for v in values)

    def role(self, headers):
        values = headers.get_all("Authorization", [])
        if len(values) != 1 or not values[0].startswith("Bearer "):
            return None
        token = values[0][7:]
        if not TOKEN.fullmatch(token):
            return None
        digest = hashlib.sha256(token.encode("ascii")).digest()
        reader, editor = (hmac.compare_digest(digest, expected) for expected in self._digests)
        return "editor" if editor else "reader" if reader else None
