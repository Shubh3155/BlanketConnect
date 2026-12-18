"""Process trusted AWS Social notifications, one SQS record at a time."""
import json


def consume(event, phone_id, receive, audio=None):
    if not phone_id:
        raise ValueError("Missing business phone ID")
    failures = []
    for record in event["Records"]:
        try:
            payload = json.loads(record["body"])
            if payload.get("Type") == "Notification":
                payload = json.loads(payload["Message"])
            entry = json.loads(payload["whatsAppWebhookEntry"])
            for change in entry["changes"]:
                if change["field"] != "messages":
                    continue
                value = change["value"]
                if value["metadata"]["phone_number_id"] != phone_id:
                    continue
                for message in value.get("messages", []):
                    if message["type"] == "audio" and audio:
                        media = message["audio"]
                        fields = (message["id"], message["from"], media["id"], media["mime_type"])
                        if not all(isinstance(s, str) and s.strip() for s in fields):
                            raise ValueError("Invalid voice message")
                        audio(*fields)
                        continue
                    if message["type"] != "text":
                        continue
                    fields = (message["id"], message["from"], message["text"]["body"])
                    if not all(isinstance(s, str) and s.strip() for s in fields):
                        raise ValueError("Invalid text message")
                    receive(*fields)
        except Exception:
            # Keep malformed records for redrive without logging personal data.
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
