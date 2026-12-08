"""Run the local web chat and optional Meta WhatsApp test webhook."""

import hashlib
import hmac
import json
import os
import re
import threading
from argparse import ArgumentParser
from collections import OrderedDict
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.error import URLError
from urllib.parse import parse_qs
from urllib.request import Request, urlopen
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from banking import ACCOUNTS, REPORTS, conversation, report_pdf

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
DEMO_FOOTER = "ABCDE Bank · Demo · Demo Accounts"

def load_settings():
    settings = {}
    config = ROOT / ".env"
    if config.is_file():
        for line in config.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                settings[key.strip()] = value.strip().strip("'\"")
    return settings | dict(os.environ)

class WhatsApp:
    def __init__(self, config):
        self.verify_token = config.get("WA_VERIFY_TOKEN", "")
        self.secret = config.get("WA_APP_SECRET", "")
        self.token = config.get("WA_ACCESS_TOKEN", "")
        self.phone_id = config.get("WA_PHONE_NUMBER_ID", "")
        self.version = config.get("WA_GRAPH_VERSION", "v27.0")
        self.testers = {number.strip().lstrip("+") for number in
                        config.get("WA_ALLOWED_SENDERS", "").split(",") if number.strip()}
        self.enabled = bool(self.verify_token and self.secret and self.token
                            and re.fullmatch(r"[0-9]+", self.phone_id)
                            and re.fullmatch(r"v[0-9]+\.[0-9]+", self.version)
                            and self.testers and all(re.fullmatch(r"[0-9]{7,15}", n) for n in self.testers))
        self.sessions = {}
        self.delivered = OrderedDict()
        self.lock = threading.Lock()

    def verify(self, query):
        supplied = query.get("hub.verify_token", [""])[0]
        challenge = query.get("hub.challenge", [""])[0]
        if (self.enabled and query.get("hub.mode") == ["subscribe"]
                and re.fullmatch(r"[0-9]{1,64}", challenge)
                and hmac.compare_digest(supplied.encode(), self.verify_token.encode())):
            return challenge
        return None

    def signed(self, raw, signature):
        expected = "sha256=" + hmac.new(self.secret.encode(), raw, hashlib.sha256).hexdigest()
        return self.enabled and hmac.compare_digest(expected.encode(), signature.encode())

    def receive(self, payload):
        if payload.get("object") != "whatsapp_business_account":
            return
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                if change.get("field") != "messages" or value.get("metadata", {}).get("phone_number_id") != self.phone_id:
                    continue
                for message in value.get("messages", []):
                    self.handle(message)

    def handle(self, message):
        sender = message.get("from")
        message_id = message.get("id")
        if not isinstance(sender, str) or sender not in self.testers or not isinstance(message_id, str):
            return
        kind = message.get("type")
        content = ""
        if kind == "text":
            content = message.get("text", {}).get("body", "")
        elif kind == "interactive":
            selection = message.get("interactive", {})
            content = (selection.get("list_reply") or selection.get("button_reply") or {}).get("id", "")
        elif kind in {"reaction", "system"}:
            return
        sender_key = hmac.new(self.secret.encode(), sender.encode(), hashlib.sha256).digest()
        with self.lock:
            if message_id in self.delivered:
                return
            reply = conversation(content[:160], self.sessions.get(sender_key))
            self.send(self.message_payload(sender, reply))
            self.sessions[sender_key] = reply["state"]
            self.delivered[message_id] = None
            if len(self.delivered) > 2000:
                self.delivered.popitem(last=False)

    @staticmethod
    def message_payload(sender, reply):
        body = f"*{reply['title']}*\n\n{reply['body']}"
        options = reply["options"]
        payload = {"messaging_product": "whatsapp", "recipient_type": "individual",
                   "to": sender, "type": "interactive"}
        if len(options) <= 3:
            action = {"buttons": [{"type": "reply",
                                   "reply": {"id": option["id"], "title": option["label"]}}
                                  for option in options]}
            kind = "button"
        else:
            if len(options) > 10:
                body += "\n\n" + "\n".join(f"Type {item['number']} for {item['label']}." for item in options[10:])
            action = {"button": "Choose an option", "sections": [{"title": "Demo options", "rows": [
                {"id": option["id"], "title": option["label"],
                 "description": f"Or type {option['number']}"} for option in options[:10]
            ]}]}
            kind = "list"
        payload["interactive"] = {"type": kind, "body": {"text": body},
                                  "footer": {"text": DEMO_FOOTER}, "action": action}
        return payload

    def send(self, payload):
        endpoint = f"https://graph.facebook.com/{self.version}/{self.phone_id}/messages"
        request = Request(endpoint, data=json.dumps(payload).encode(), method="POST",
                          headers={"Content-Type": "application/json",
                                   "Authorization": f"Bearer {self.token}"})
        with urlopen(request, timeout=8) as response:
            response.read()

def application(whatsapp):
    def handle(env, start_response):
        path, method = env["PATH_INFO"], env["REQUEST_METHOD"]

        def respond(status, data, content_type="text/plain; charset=utf-8", extra=()):
            if isinstance(data, str):
                data = data.encode()
            start_response(status, [
                ("Content-Type", content_type), ("Content-Length", str(len(data))),
                ("X-Content-Type-Options", "nosniff"), ("Cache-Control", "no-store"),
                ("Referrer-Policy", "no-referrer"),
                ("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"),
                *extra,
            ])
            return [data]

        if method == "GET" and path in STATIC:
            name, content_type = STATIC[path]
            return respond("200 OK", (ROOT / "web" / name).read_bytes(), content_type)
        if method == "GET" and path == "/health":
            return respond("200 OK", "ok")
        if method == "GET" and path == "/webhook":
            challenge = whatsapp.verify(parse_qs(env.get("QUERY_STRING", "")))
            return respond("200 OK", challenge) if challenge else respond("403 Forbidden", "Verification refused")
        if method == "GET" and path.startswith("/reports/"):
            match = re.fullmatch(r"/reports/(demo-[0-9]{2})/([a-z0-9-]+)\.pdf", path)
            if match and match[1] in ACCOUNTS and match[2] in REPORTS:
                return respond("200 OK", report_pdf(match[2], match[1]), "application/pdf",
                               (("Content-Disposition", f'attachment; filename="{match[1]}-{match[2]}.pdf"'),))
        if method == "POST" and path in {"/api/chat", "/webhook"}:
            try:
                length = int(env.get("CONTENT_LENGTH") or 0)
            except ValueError:
                return respond("400 Bad Request", "Invalid request length")
            if not 0 < length <= (65536 if path == "/webhook" else 4096):
                return respond("413 Payload Too Large", "Invalid payload size")
            raw = env["wsgi.input"].read(length)
            if path == "/webhook" and not whatsapp.signed(raw, env.get("HTTP_X_HUB_SIGNATURE_256", "")):
                return respond("403 Forbidden", "Invalid signature or WhatsApp is disabled")
            try:
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError
            except (ValueError, UnicodeError):
                return respond("400 Bad Request", "Expected a JSON object")
            if path == "/webhook":
                try:
                    whatsapp.receive(data)
                except (URLError, TimeoutError):
                    print("WhatsApp delivery failed. Check the test token, phone ID and API version.", flush=True)
                    return respond("502 Bad Gateway", "WhatsApp delivery failed")
                except (AttributeError, TypeError):
                    return respond("400 Bad Request", "Malformed WhatsApp event")
                return respond("200 OK", "ok")
            message = data.get("message", "")
            state = data.get("state", {})
            if not isinstance(message, str) or len(message) > 160 or not isinstance(state, dict):
                return respond("400 Bad Request", "Invalid chat input")
            return respond("200 OK", json.dumps(conversation(message, state), ensure_ascii=False),
                           "application/json; charset=utf-8")
        return respond("404 Not Found", "Not found")
    return handle

class DemoServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

class PrivateLogHandler(WSGIRequestHandler):
    def log_request(self, *args):
        pass

if __name__ == "__main__":
    parser = ArgumentParser(description="ABCDE Bank demo server")
    parser.add_argument("--port", type=int, default=8080)
    arguments = parser.parse_args()
    channel = WhatsApp(load_settings())
    with make_server("127.0.0.1", arguments.port, application(channel),
                     server_class=DemoServer, handler_class=PrivateLogHandler) as server:
        print(f"ABCDE Bank: http://127.0.0.1:{server.server_port}", flush=True)
        print(f"WhatsApp test webhook: {'enabled' if channel.enabled else 'disabled'}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
