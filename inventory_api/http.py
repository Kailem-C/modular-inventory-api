"""Bounded, loopback-only HTTP adapter; not an Internet-facing web server."""
import json
import re
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from .domain import Conflict, InvalidInput, NotFound

MAX_BODY = 4096
ITEM_PATH = re.compile(r"/items/([A-Z0-9][A-Z0-9-]{0,31})", re.ASCII)


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput()
        result[key] = value
    return result


def no_constant(value):
    raise InvalidInput()


class RequestError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


class InventoryServer(HTTPServer):
    request_queue_size = 8

    def __init__(self, address, service, auth):
        if address[0] != "127.0.0.1":
            raise ValueError("Loopback required")
        self.service, self.auth = service, auth
        super().__init__(address, Handler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(3)
        return sock, address

    def handle_error(self, request, client_address):
        # Never dump raw requests, secrets or stack traces to clients or logs.
        pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "InventoryDemo"
    sys_version = ""

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": "request_rejected"})

    def handle_expect_100(self):
        self.reply(417, {"error": "request_rejected"})
        return False

    def reply(self, status, body):
        payload = json.dumps(body, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def framing(self, wants_body):
        if self.headers.get_all("Transfer-Encoding") or self.headers.get_all("Expect"):
            raise RequestError(400, "unsupported_framing")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) > 1 or (lengths and not re.fullmatch(r"[0-9]{1,9}", lengths[0])):
            raise RequestError(400, "invalid_length")
        length = int(lengths[0]) if lengths else 0
        if length > MAX_BODY:
            raise RequestError(413, "body_too_large")
        if wants_body and not lengths:
            raise RequestError(411, "length_required")
        if not wants_body and length != 0:
            raise RequestError(400, "unexpected_body")
        return length

    def body(self, length):
        if self.headers.get_all("Content-Type", []) != ["application/json"]:
            raise RequestError(415, "unsupported_media_type")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise InvalidInput()
        try:
            return json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates,
                              parse_constant=no_constant)
        except (ValueError, RecursionError) as exc:
            raise InvalidInput() from exc

    def verify_request_origin(self):
        # HTTPServer normalizes leading double slashes in self.path. Validate
        # the original target as received before relying on the parsed path.
        parts = self.requestline.split()
        if len(parts) != 3 or (parts[1] != "/items" and not ITEM_PATH.fullmatch(parts[1])):
            raise RequestError(404, "not_found")
        if parts[1] != self.path:
            raise RequestError(400, "invalid_target")
        expected = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get_all("Host", []) != [expected]:
            raise RequestError(400, "invalid_host")

    def dispatch(self):
        try:
            self.verify_request_origin()
            role = self.server.auth.role(self.headers)
            if role is None:
                raise RequestError(401, "authentication_required")
            method = self.command
            if method in {"POST", "PATCH"} and role != "editor":
                raise RequestError(403, "forbidden")
            length = self.framing(method in {"POST", "PATCH"})
            item = ITEM_PATH.fullmatch(self.path)
            service = self.server.service
            if method == "GET" and self.path == "/items":
                self.reply(200, {"items": [asdict(i) for i in service.list()]})
            elif method == "GET" and item:
                self.reply(200, asdict(service.get(item[1])))
            elif method == "POST" and self.path == "/items":
                self.reply(201, asdict(service.create(self.body(length))))
            elif method == "PATCH" and item:
                self.reply(200, asdict(service.update(item[1], self.body(length))))
            else:
                raise RequestError(404, "not_found")
        except RequestError as exc:
            self.reply(exc.status, {"error": exc.code})
        except InvalidInput:
            self.reply(400, {"error": "invalid_input"})
        except Conflict:
            self.reply(409, {"error": "conflict"})
        except NotFound:
            self.reply(404, {"error": "not_found"})
        except (OSError, TimeoutError):
            self.close_connection = True
        except Exception:
            self.reply(500, {"error": "internal_error"})

    do_GET = do_POST = do_PATCH = dispatch
