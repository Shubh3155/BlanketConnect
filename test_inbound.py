import json
import unittest
from unittest.mock import Mock

from src.inbound import consume


def record(messages, wrapped=False):
    value = {"metadata": {"phone_number_id": "business"}, "messages": messages}
    entry = {"changes": [{"field": "messages", "value": value}]}
    body = json.dumps({"whatsAppWebhookEntry": json.dumps(entry)})
    if wrapped:
        body = json.dumps({"Type": "Notification", "Message": body})
    return {"messageId": "queue1", "body": body}


def text(body, sender="synthetic", mid="wamid.1"):
    return {"id": mid, "from": sender, "type": "text", "text": {"body": body}}


class Inbound(unittest.TestCase):
    def test_raw_and_wrapped(self):
        for wrapped in (True, False):
            receive = Mock()
            item = record([{"type": "audio"}, text("hi")], wrapped)
            self.assertEqual(consume({"Records": [item]}, "business", receive),
                             {"batchItemFailures": []})
            receive.assert_called_once_with("wamid.1", "synthetic", "hi")

    def test_wrong_business(self):
        receive = Mock()
        consume({"Records": [record([text("hi")])]}, "other", receive)
        receive.assert_not_called()

    def test_retry_only_failed_records(self):
        receive = Mock(side_effect=TimeoutError)
        records = [record([]), record([text("hi")]), {"messageId": "bad", "body": "?"}]
        records[0]["messageId"] = "ok"
        self.assertEqual(consume({"Records": records}, "business", receive),
                         {"batchItemFailures": [{"itemIdentifier": "queue1"},
                                                {"itemIdentifier": "bad"}]})
