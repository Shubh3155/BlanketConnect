import json
import unittest
from unittest.mock import Mock

from src.chat import receiver
from src.extraction import bedrock, suggestion
from src.language import details


def answer(data):
    return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": json.dumps(data)}]}}}


class Extraction(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.extract = bedrock(self.client, "test-model")
        self.data = dict(action="request", quantity=7, area="Dadar", urgency="today")
        self.client.converse.return_value = answer(self.data)

    def test_suggestion_requires_separate_command(self):
        store, reply = Mock(), Mock()
        receive = receiver(store, {"sender": ("shelter", "s")}, reply, self.extract)
        for body in ["Could our shelter get seven blankets in Dadar today?",
                     "दादर में आज सात कंबलों की जरूरत है", "Aaj Dadar mein saat kambal milenge?"]:
            receive("id", "sender", body)
            proposed = reply.call_args.args[2].splitlines()[-1]
            self.assertEqual(proposed, "REQUEST 7 in Dadar today")
            self.assertEqual(details(proposed), (("request", 7), {"area": "Dadar", "urgency": "today"}))
            store.apply.assert_not_called()
        receive("confirmation", "sender", proposed)
        store.apply.assert_called_once()
        self.assertEqual(self.client.converse.call_count, 3)

    def test_reject_invalid_predictions(self):
        for data in [None, {}, dict(self.data, action="verify"), dict(self.data, quantity=True),
                     dict(self.data, area="unknown"), dict(self.data, urgency="critical"),
                     dict(self.data, actor="x"), dict(self.data, quantity=0)]:
            self.client.converse.return_value = answer(data)
            self.assertIsNone(self.extract("unclear"))

    def test_roles_and_failures(self):
        self.assertIn("role", suggestion("unclear", "donor", self.extract))
        self.client.converse.return_value = {"stopReason": "max_tokens"}
        self.assertIn("Nothing recorded", suggestion("unclear", "shelter", self.extract))
        self.client.reset_mock()
        receiver(Mock(), {}, Mock(), self.extract)("id", "unknown", "unclear")
        self.client.converse.assert_not_called()
