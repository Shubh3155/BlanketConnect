"""Local adapter. Inject a trusted directory and an idempotent reply sink."""
from hashlib import sha256
import re


def receiver(store, directory, reply):
    def receive(mid, sender, body):
        key = "wa:" + sha256(mid.encode()).hexdigest()
        role, actor = directory.get(sender, (None, None))
        match = re.fullmatch(r"(donate|request) +([1-9][0-9]{0,5})", body.strip().lower())
        if not actor:
            answer = "Please contact your NGO to register."
        elif role == "volunteer":
            answer = "Volunteer assignments are not available in this demo yet."
        elif not match:
            answer = "Send DONATE 5 as a donor or REQUEST 5 as a shelter."
        else:
            action, count = match.groups()
            if role != {"donate": "donor", "request": "shelter"}[action]:
                answer = "Your registered role cannot use that command."
            else:
                store.apply(key, action, actor, quantity=int(count))
                label = "Donation" if action == "donate" else "Request"
                answer = f"{label} recorded for {count} blanket(s)."
        reply(key, sender, answer)
    return receive
