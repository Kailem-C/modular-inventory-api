import http.client
import json
import secrets
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from inventory_api.auth import Authenticator
from inventory_api.http import InventoryServer
from inventory_api.service import InventoryService
from inventory_api.storage import SqliteRepository


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = SqliteRepository(Path(self.tmp.name) / "items.sqlite3")
        self.db.migrate()
        self.reader, self.editor = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        auth = Authenticator({"INVENTORY_READER_TOKEN": self.reader,
                              "INVENTORY_EDITOR_TOKEN": self.editor})
        self.server = InventoryServer(("127.0.0.1", 0), InventoryService(self.db), auth)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def call(self, method="GET", path="/items", token=None, body=None, headers=None):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = dict(headers or {})
        if token:
            headers["Authorization"] = "Bearer " + token
        if body is not None:
            if not isinstance(body, str):
                body = json.dumps(body)
            headers.setdefault("Content-Type", "application/json")
        try:
            client.request(method, path, body, headers)
            response = client.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, json.loads(response.read())
        finally:
            client.close()

    def create(self):
        return self.call("POST", token=self.editor,
                         body={"sku": "A-1", "name": "Demo washer", "quantity": 4})

    def test_no_token(self):
        self.assertEqual(self.call()[0], 401)

    def test_wrong_token(self):
        self.assertEqual(self.call(token=secrets.token_urlsafe(32))[0], 401)

    def test_reader_cannot_create_or_patch(self):
        self.assertEqual(self.call("POST", token=self.reader, body={})[0], 403)
        self.assertEqual(self.call("PATCH", "/items/A-1", self.reader, {})[0], 403)
        self.assertEqual(self.call(token=self.reader)[1], {"items": []})

    def test_crud_and_conflict(self):
        self.assertEqual(self.create()[0], 201)
        self.assertEqual(self.create()[0], 409)
        self.assertEqual(self.call("GET", "/items/A-1", self.reader)[1]["quantity"], 4)
        self.assertEqual(self.call("PATCH", "/items/A-1", self.editor,
                                   {"quantity": 7, "version": 1})[1]["version"], 2)
        self.assertEqual(self.call("PATCH", "/items/A-1", self.editor,
                                   {"quantity": 8, "version": 1})[0], 409)
        self.assertEqual(self.call("GET", "/items/A-1", self.reader)[1]["quantity"], 7)

    def test_missing(self):
        self.assertEqual(self.call("GET", "/items/B", self.reader)[0], 404)
        self.assertEqual(self.call("PATCH", "/items/B", self.editor,
                                   {"quantity": 0, "version": 1})[0], 404)

    def test_validation(self):
        for value in (True, -1, 1000001, 1.2, "2", None):
            with self.subTest(value=value):
                self.assertEqual(self.call("POST", token=self.editor,
                    body={"sku": "A", "name": "Demo", "quantity": value})[0], 400)
        self.assertEqual(self.call("POST", token=self.editor,
                                   body={"sku": "A", "name": "\n", "quantity": 1})[0], 400)
        self.assertEqual(self.call("POST", token=self.editor,
                                   body={"sku": "A", "name": "Demo", "quantity": 1, "role":"editor"})[0], 400)

    def test_injection(self):
        name = "Widget'); DROP TABLE items; --"
        self.assertEqual(self.call("POST", token=self.editor,
                         body={"sku": "A", "name": name, "quantity": 1})[0], 201)
        self.assertEqual(self.call("GET", "/items/A", self.reader)[1]["name"], name)
        self.assertEqual(self.call("GET", "/items/A%27", self.reader)[0], 404)
        self.assertEqual(self.call("POST", token=self.editor,
                         body={"sku": "A' OR 1=1", "name": "Demo", "quantity": 1})[0], 400)

    def test_bad_json_and_type(self):
        for body in ("{", '{"sku":"A","sku":"B","name":"Demo","quantity":1}',
                     '{"sku":"A","name":"Demo","quantity":NaN}', "[]"):
            self.assertEqual(self.call("POST", token=self.editor, body=body)[0], 400)
        self.assertEqual(self.call("POST", token=self.editor, body="{}",
                                   headers={"Content-Type":"text/plain"})[0], 415)

    def raw_headers(self, extra):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            client.putrequest("GET", "/items")
            client.putheader("Authorization", "Bearer " + self.reader)
            for name, value in extra:
                client.putheader(name, value)
            client.endheaders()
            response = client.getresponse()
            response.read()
            return response.status
        finally:
            client.close()

    def test_duplicate_credentials_and_length(self):
        self.assertEqual(self.raw_headers([("Authorization", "Bearer " + self.editor)]), 401)
        self.assertEqual(self.raw_headers([("Content-Length", "0"), ("Content-Length", "0")]), 400)

    def raw_request(self, target, hosts):
        lines = [f"GET {target} HTTP/1.1",
                 "Authorization: Bearer " + self.reader]
        lines += ["Host: " + host for host in hosts]
        lines += ["Connection: close", "", ""]
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=5) as conn:
            conn.sendall("\r\n".join(lines).encode("ascii"))
            with conn.makefile("rb") as response:
                status_line = response.readline().decode("ascii")
                while response.readline() not in (b"\r\n", b""):
                    pass
                body = json.load(response)
                return int(status_line.split()[1]), body

    def test_host_validation(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        self.assertEqual(self.raw_request("/items", [expected]), (200, {"items": []}))
        for hosts in ([], ["example.invalid"], [expected, expected], ["localhost:" + str(self.server.server_port)]):
            with self.subTest(hosts=hosts):
                self.assertEqual(self.raw_request("/items", hosts),
                                 (400, {"error": "invalid_host"}))

    def test_exact_raw_targets(self):
        host = f"127.0.0.1:{self.server.server_port}"
        for target in ("//items", "///items", "/items?x=1", "/items%2f", "/items/A%2D1",
                       "http://" + host + "/items", "/items/../items", "/items#fragment"):
            with self.subTest(target=target):
                self.assertEqual(self.raw_request(target, [host]), (404, {"error": "not_found"}))

    def test_body_limit(self):
        self.assertEqual(self.call("POST", token=self.editor, body="x"*4097)[0], 413)

    def test_framing(self):
        self.assertEqual(self.call("GET", token=self.reader, body="{}")[0], 400)
        self.assertEqual(self.call("POST", token=self.editor, body="{}",
                                   headers={"Transfer-Encoding":"chunked"})[0], 400)

    def test_migration_idempotent(self):
        self.create()
        self.db.migrate()
        self.assertEqual(self.call(token=self.reader)[1]["items"][0]["sku"], "A-1")

    def test_repository_failure_is_safe(self):
        def fail():
            raise RuntimeError("private synthetic database path")
        self.db.list = fail
        self.assertEqual(self.call(token=self.reader),
                         (500, {"error": "internal_error"}))

    def test_loopback_only(self):
        with self.assertRaises(ValueError):
            InventoryServer(("0.0.0.0", 0), None, None)


class AuthTests(unittest.TestCase):
    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            Authenticator({})
        value = secrets.token_urlsafe(32)
        with self.assertRaises(ValueError):
            Authenticator({"INVENTORY_READER_TOKEN": value,
                           "INVENTORY_EDITOR_TOKEN": value})
