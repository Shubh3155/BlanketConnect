"""Local adapter. Inject a trusted directory and an idempotent reply sink."""
from hashlib import sha256
from .language import parse, response


def receiver(store, directory, reply):
    def receive(mid, sender, body):
        key = "wa:" + sha256(mid.encode()).hexdigest()
        role, actor = directory.get(sender, (None, None))
        intent = parse(body)
        if not actor:
            result = "register"
        elif role == "volunteer":
            result = "volunteer"
        elif not intent:
            result = "clarify"
        elif role != {"donate": "donor", "request": "shelter"}[intent.action]:
            result = "denied"
        else:
            store.apply(key, intent.action, actor, quantity=intent.quantity)
            result = intent.action
        reply(key, sender, response(body, result, intent.quantity if intent else None))
    return receive
