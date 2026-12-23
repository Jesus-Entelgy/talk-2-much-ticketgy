import json
import os
import tempfile
import threading
import unittest
from contextlib import contextmanager, redirect_stderr
from http.server import ThreadingHTTPServer
from io import StringIO
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import server


class FoundryWebhookTests(unittest.TestCase):
    def setUp(self):
        self.previous_db_path = server.DB_PATH
        self.real_db = server.db
        self.previous_env = {
            key: os.environ.get(key)
            for key in (
                "FOUNDRY_WEBHOOK_TOKEN",
                "FOUNDRY_TICKET_USER_EMAIL",
                "FOUNDRY_WEBHOOK_DEBUG",
            )
        }
        self.temp_dir = tempfile.TemporaryDirectory()
        server.DB_PATH = os.path.join(self.temp_dir.name, "ticketgy.db")
        self.database_patch = patch("server.db", side_effect=self.closing_db)
        self.database_patch.start()
        self.token = "test-" + "x" * 40
        os.environ["FOUNDRY_WEBHOOK_TOKEN"] = self.token
        os.environ["FOUNDRY_TICKET_USER_EMAIL"] = "foundry@ticketgy.test"
        os.environ["FOUNDRY_WEBHOOK_DEBUG"] = "0"

        server.init_db()
        with server.db() as conn:
            conn.execute(
                "INSERT INTO users (first_name, last_name, email, password) "
                "VALUES (?, ?, ?, ?)",
                ("Foundry", "Integration", "foundry@ticketgy.test",
                 server.hash_password("unused-test-password")),
            )
            self.owner_id = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("foundry@ticketgy.test",)
            ).fetchone()["id"]

        self.detect_incident = patch("server.detect_incident")
        self.detect_incident.start()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:{}/api/integrations/foundry/tickets".format(
            self.httpd.server_port
        )

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join()
        self.detect_incident.stop()
        self.database_patch.stop()
        server.DB_PATH = self.previous_db_path
        for key, value in self.previous_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.temp_dir.cleanup()

    @contextmanager
    def closing_db(self):
        connection = self.real_db()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def request(self, body, token=None, url=None):
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        request = Request(
            url or self.url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def valid_body(self):
        return {
            "ticket": {
                "title": "Foundry webhook test",
                "summary": "Ticket creado desde la integración",
                "category": "Red y VPN",
                "priority": "Media",
                "impact": "Solo a mí",
                "affected_system": "VPN",
                "error_message": "Error de prueba",
                "started_at": "2026-12-22T09:00:00",
                "steps_tried": [],
            }
        }

    def test_requires_service_bearer_token(self):
        status, body = self.request(self.valid_body())

        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "Credencial de integración no válida")

    def test_creates_ticket_for_configured_service_user(self):
        status, body = self.request(self.valid_body(), token=self.token)

        self.assertEqual(status, 201)
        self.assertEqual(body["ticket"]["requester"]["email"], "foundry@ticketgy.test")
        with server.db() as conn:
            ticket = conn.execute(
                "SELECT user_id FROM tickets WHERE id = ?", (body["ticket"]["id"],)
            ).fetchone()
        self.assertEqual(ticket["user_id"], self.owner_id)

    def test_incomplete_ticket_logs_invalid_fields_without_ticket_content(self):
        body = self.valid_body()
        del body["ticket"]["title"]
        body["ticket"]["priority"] = "Urgente"
        body["ticket"]["summary"] = "contenido confidencial"
        console = StringIO()

        with redirect_stderr(console):
            status, response = self.request(body, token=self.token)

        self.assertEqual(status, 400)
        self.assertEqual(response["error"], "Ticket incompleto")
        self.assertIn("title es obligatorio", console.getvalue())
        self.assertIn("priority debe ser uno de:", console.getvalue())
        self.assertNotIn("contenido confidencial", console.getvalue())

    def test_debug_mode_logs_received_body(self):
        os.environ["FOUNDRY_WEBHOOK_DEBUG"] = "1"
        body = self.valid_body()
        body["ticket"]["summary"] = "Descripción para depuración"
        console = StringIO()

        with redirect_stderr(console):
            status, _ = self.request(body, token=self.token)

        self.assertEqual(status, 201)
        self.assertIn("Webhook Foundry recibido:", console.getvalue())
        self.assertIn("Descripción para depuración", console.getvalue())
        self.assertIn(
            '"ticket":{"title":"Foundry webhook test"',
            console.getvalue(),
        )
        self.assertIn("Webhook Foundry ticket recibido:", console.getvalue())
        self.assertIn("'priority': 'Media'", console.getvalue())
        self.assertNotIn(self.token, console.getvalue())

    def test_missing_service_user_configuration_does_not_create_ticket(self):
        os.environ.pop("FOUNDRY_TICKET_USER_EMAIL")

        status, body = self.request(self.valid_body(), token=self.token)

        self.assertEqual(status, 503)
        self.assertEqual(body["error"], "Solicitante de integración no configurado")
        with server.db() as conn:
            count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        self.assertEqual(count, 0)

    def test_rejects_malformed_optional_messages(self):
        body = self.valid_body()
        body["messages"] = [{"role": "system", "content": "not accepted"}]

        status, response = self.request(body, token=self.token)

        self.assertEqual(status, 400)
        self.assertEqual(response["error"], "Historial de mensajes no válido")

    def test_existing_user_route_still_requires_session(self):
        status, body = self.request(
            self.valid_body(),
            token=self.token,
            url=self.url.replace(
                "/api/integrations/foundry/tickets", "/api/tickets"
            ),
        )

        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "No has iniciado sesión")
