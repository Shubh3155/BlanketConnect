"""Local adapter. Inject a trusted directory and an idempotent reply sink."""
from hashlib import sha256
from .extraction import suggestion
from .language import details, response, urgency_label


def receiver(store, directory, reply, extract=None):
    def receive(mid, sender, body):
        key = "wa:" + sha256(mid.encode()).hexdigest()
        role, actor = directory.get(sender, (None, None))
        intent, attributes = details(body)
        if not actor:
            result = "register"
        elif role == "volunteer":
            result = "volunteer"
        elif not intent:
            if extract and role in ("donor", "shelter"):
                reply(key, sender, suggestion(body, role, extract))
                return
            result = "clarify"
        elif role != {"donate": "donor", "request": "shelter"}[intent.action]:
            result = "denied"
        else:
            store.apply(key, intent.action, actor, quantity=intent.quantity, **attributes)
            result = intent.action
        answer = response(body, result, intent.quantity if intent else None)
        if result in ("donate", "request") and "area" in attributes:
            answer += " · " + attributes["area"]
        if result in ("donate", "request") and "urgency" in attributes:
            answer += " · " + urgency_label(body, attributes["urgency"])
        reply(key, sender, answer)
    return receive
