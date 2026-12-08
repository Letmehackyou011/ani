import hashlib
import hmac
import io
import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError

from banking import ACCOUNTS, MENUS, PARENTS, conversation, inr, slug
from server import WhatsApp, application

TEST_CONFIG = {
    "WA_PHONE_NUMBER_ID": "123456",
    "WA_APP_SECRET": "test-secret",
    "WA_VERIFY_TOKEN": "test-verify",
    "WA_ACCESS_TOKEN": "test-token",
    "WA_ALLOWED_SENDERS": "10000000001,10000000002",
}

class DemoTest(unittest.TestCase):
    def setUp(self):
        self.wa = WhatsApp(TEST_CONFIG)
        self.wa.send = Mock()
        self.app = application(self.wa)

    def call(self, path, method="GET", payload=None, query="", signed=False):
        raw = json.dumps(payload).encode() if payload is not None else b""
        env = {"PATH_INFO": path, "REQUEST_METHOD": method, "QUERY_STRING": query,
               "wsgi.input": io.BytesIO(raw), "CONTENT_LENGTH": str(len(raw))}
        if signed:
            env["HTTP_X_HUB_SIGNATURE_256"] = "sha256=" + hmac.new(
                b"test-secret", raw, hashlib.sha256).hexdigest()
        response = {}
        def capture(status, headers):
            response.update(status=status, headers=dict(headers))
        body = b"".join(self.app(env, capture))
        return response, body

    def chat(self, message, state=None):
        response, body = self.call("/api/chat", "POST", {"message": message, "state": state or {}})
        self.assertEqual(response["status"], "200 OK")
        return json.loads(body)

    def event(self, message_id, text=None, selection=None, sender="10000000001", phone="123456"):
        message = {"id": message_id, "from": sender}
        if selection:
            message.update(type="interactive", interactive={"type": "list_reply", "list_reply": {"id": selection}})
        else:
            message.update(type="text", text={"body": text})
        return {"object": "whatsapp_business_account", "entry": [{"changes": [{"field": "messages",
                 "value": {"metadata": {"phone_number_id": phone}, "messages": [message]}}]}]}

    def test_browser_and_handwritten_balances(self):
        self.assertIn(b"Chat banking", self.call("/")[1])
        menu = self.chat("Hi")
        self.assertEqual(tuple(x["label"] for x in menu["options"]), MENUS["menu"])
        for index, amount in enumerate((25000, 15000, 8000, 75000, 100000, 500000, 70), 1):
            profiles = self.chat("1", menu["state"])
            balance = self.chat(str(index), profiles["state"])
            self.assertIn(inr(amount), balance["body"])
            self.assertEqual(balance["state"]["account"], f"demo-{index:02}")

    def test_report_routes_and_pdf_structure(self):
        profile = self.chat("demo-01")
        for service in ("get-mini-statement", "deposit-certificate", "deposit-statement", "pension-slip"):
            reply = self.chat(service, profile["state"])
            response, pdf = self.call(reply["report"])
            self.assertEqual(response["headers"]["Content-Type"], "application/pdf")
            self.assertTrue(pdf.startswith(b"%PDF-1.4"))
            self.assertIn(b"Akash Patil", pdf)
            offset = int(pdf.split(b"startxref\n")[1].splitlines()[0])
            self.assertEqual(pdf[offset:offset + 4], b"xref")
        self.assertTrue(self.call("/reports/demo-08/deposit-certificate.pdf")[0]["status"].startswith("404"))

    def test_card_simulation_and_navigation(self):
        card_action = self.chat("block debit card")
        confirm = self.chat("demo-03", card_action["state"])
        self.assertEqual(confirm["state"]["screen"], "confirm")
        back = self.chat("2", confirm["state"])
        self.assertEqual(back["title"], "Debit Card Services")
        confirm = self.chat("block debit card", back["state"])
        result = self.chat("1", confirm["state"])
        self.assertIn("Simulation complete", result["body"])
        self.assertEqual(self.chat("1", result["state"])["title"], "Debit Card Services")
        self.assertEqual(self.chat("1", self.chat("Debit Card Info")["state"])["title"], "Debit Card Services")

    def test_catalogue_options_resolve_and_fit_whatsapp(self):
        states = {"account": next(iter(ACCOUNTS))}
        for key, labels in MENUS.items():
            menu = conversation(key, states)
            interactive = WhatsApp.message_payload("10000000001", menu)["interactive"]
            self.assertLessEqual(len(interactive["body"]["text"]), 1024)
            if interactive["type"] == "list":
                rows = interactive["action"]["sections"][0]["rows"]
                self.assertLessEqual(len(rows), 10)
                self.assertTrue(all(len(row["title"]) <= 24 for row in rows))
            for label in labels:
                with self.subTest(menu=key, label=label):
                    self.assertEqual(PARENTS[slug(label)], key)
                    reply = conversation(slug(label), menu["state"])
                    self.assertEqual(reply["title"], label)
                    outgoing = WhatsApp.message_payload("10000000001", reply)["interactive"]
                    if outgoing["type"] == "button":
                        self.assertTrue(all(len(x["reply"]["title"]) <= 20 for x in outgoing["action"]["buttons"]))

    def test_webhook_verification_and_sender_filtering(self):
        query = "hub.mode=subscribe&hub.verify_token=test-verify&hub.challenge=42"
        self.assertEqual(self.call("/webhook", query=query)[1], b"42")
        self.assertTrue(self.call("/webhook", query="")[0]["status"].startswith("403"))
        self.assertTrue(self.call("/webhook", "POST", self.event("one", "hi"))[0]["status"].startswith("403"))
        for event in (self.event("one", "hi", sender="10000000009"), self.event("two", "hi", phone="999")):
            self.assertTrue(self.call("/webhook", "POST", event, signed=True)[0]["status"].startswith("200"))
        self.wa.send.assert_not_called()

    def test_whatsapp_interactive_reply_duplicate_and_isolation(self):
        events = (self.event("one", "hi"), self.event("two", selection="get-balance"),
                  self.event("three", selection="demo-01"))
        for payload in (*events, events[-1]):
            self.assertTrue(self.call("/webhook", "POST", payload, signed=True)[0]["status"].startswith("200"))
        self.assertEqual(self.wa.send.call_count, 3)
        self.assertIn("₹25,000.00", self.wa.send.call_args.args[0]["interactive"]["body"]["text"])
        self.call("/webhook", "POST", self.event("four", "balance", sender="10000000002"), signed=True)
        self.assertIn("Choose a sample account", self.wa.send.call_args.args[0]["interactive"]["body"]["text"])

    def test_whatsapp_graph_request(self):
        adapter = WhatsApp(TEST_CONFIG)
        payload = WhatsApp.message_payload("10000000001", conversation("hi"))
        with patch("server.urlopen") as transport:
            adapter.send(payload)
        request = transport.call_args.args[0]
        self.assertEqual(request.full_url, "https://graph.facebook.com/v27.0/123456/messages")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(json.loads(request.data), payload)

    def test_whatsapp_failure_can_retry(self):
        self.wa.send.side_effect = [URLError("mocked"), None]
        payload = self.event("retry", "hi")
        self.assertTrue(self.call("/webhook", "POST", payload, signed=True)[0]["status"].startswith("502"))
        self.assertTrue(self.call("/webhook", "POST", payload, signed=True)[0]["status"].startswith("200"))
        self.assertEqual(self.wa.send.call_count, 2)
