"""Synthetic WhatsApp traffic through the same parser, matcher and trip store."""
import json
import time
from hashlib import sha256

from .chat import receiver
from .inbound import consume
from .language import details, language_index
from .geography import POINTS


CONTACTS = {
    "kurla": ("Kurla Night Shelter", "shelter"),
    "andheri": ("Andheri Collection Hub", "donor"),
    "volunteer": ("Volunteer V-105", "volunteer"),
    "powai": ("Powai Relief Group", "donor"),
}


def envelope(mid, sender, body):
    value = {"metadata": {"phone_number_id": "sandbox"},
             "messages": [{"id": mid, "from": sender, "type": "text", "text": {"body": body}}]}
    entry = {"changes": [{"field": "messages", "value": value}]}
    event = {"whatsAppWebhookEntry": json.dumps(entry)}
    return {"Records": [{"messageId": mid, "body": json.dumps(event)}]}


class Inbox:
    def __init__(self, app):
        self.app = app
        self.threads = {key: dict(id=key, name=name, role=role, messages=[])
                        for key, (name, role) in CONTACTS.items()}
        self.processed = {}

    def post(self, mid, sender, text, outbound=False, record_id=None):
        if sender not in CONTACTS or not isinstance(text, str) or not 0 < len(text.strip()) <= 400:
            raise ValueError("Choose a demo contact and enter 1–400 characters")
        body = text.strip()
        if mid in self.processed:
            if self.processed[mid] != (sender, body, outbound):
                raise ValueError("Message ID already used")
            return
        messages = self.threads[sender]["messages"]
        if outbound:
            messages.append(dict(kind="coordinator", body=body, at=time.time()))
        else:
            def handle(event_id, contact, message):
                answer, record = self._receive(event_id, contact, message, record_id)
                messages.extend([dict(kind="incoming", body=message, at=time.time()),
                                 dict(kind="auto", body=answer, at=time.time(), record=record)])

            result = consume(envelope(mid, sender, body), "sandbox", handle)
            if result["batchItemFailures"]:
                raise ValueError("Message could not be processed. Refresh and retry.")
        self.processed[mid] = sender, body, outbound

    def _receive(self, mid, sender, body, record_id):
        role = CONTACTS[sender][1]
        if role == "volunteer":
            return self._volunteer(body)
        intent, attrs = details(body)
        if intent and attrs.get("area") not in POINTS:
            example = "DONATE 5 in Andheri" if role == "donor" else "REQUEST 5 in Kurla"
            return (("Nothing recorded. Include a supported area, e.g. ",
                     "दर्ज नहीं हुआ। कृपया अपना इलाका भी लिखें, जैसे ",
                     "Record nahi hua. Area bhi likhein, jaise ")[language_index(body)] + example, None)
        # The demo ledger has one lot per actor. Give every incoming lot its own ID
        # so later messages from one contact never duplicate an aggregate balance.
        lot = record_id or "WA-" + sha256(mid.encode()).hexdigest()[:12].upper()
        replies = []
        receive = receiver(self.app.store, {sender: (role, lot)},
                           lambda key, target, reply: replies.append(reply))
        receive(mid, sender, body)
        accepted = intent and role == {"donate": "donor", "request": "shelter"}[intent.action]
        return replies[0], lot if accepted else None

    def _volunteer(self, body):
        data = self.app.records()
        job_id = data.get("active#V-105")
        job = data.get("jobs#" + str(job_id))
        if not job or job["volunteer"] != "V-105":
            return "No active offer for this volunteer.", None
        parts = body.upper().split()
        actions = {"offered": ["ACCEPT", "DECLINE"], "assigned": ["PICKUP", "DECLINE"],
                   "in_transit": ["DELIVER"]}.get(job["status"], [])
        if len(parts) != 2 or parts[1] != job_id or parts[0] not in actions:
            options = " or ".join(a+" "+job_id for a in actions)
            return ("Reply with " + options if options else "Waiting for shelter verification."), job_id
        self.app.advance(job_id, parts[0].lower())
        return {"ACCEPT": "Offer accepted.", "DECLINE": "Offer declined.",
                "PICKUP": "Pickup recorded.", "DELIVER": "Delivery recorded. Waiting for shelter verification."}[parts[0]], job_id
