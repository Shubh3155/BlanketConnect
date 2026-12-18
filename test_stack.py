import os
from unittest.mock import patch
import test_store
import stack
from src.matching import reserve
from src.store import Store


class Deployment(test_store.TableFixture):
    @patch.dict(os.environ, TABLE="relief", AWS_DEFAULT_REGION="ap-south-1")
    def test_delivery_artifact(self):
        resources = stack.build()["Resources"]
        flow = resources["DeliveryFlow"]["Properties"]["Definition"]
        states = flow["States"]
        for state in states.values():
            for edge in [state, *state.get("Choices", [])]:
                for field in ("Next", "Default"):
                    if field in edge:
                        self.assertIn(edge[field], states)
        self.assertEqual(states["WaitForReply"]["Next"], flow["StartAt"])
        namespace = {}
        exec(resources["Commands"]["Properties"]["Code"]["ZipFile"], namespace)
        self.send("d", "donate", "d", quantity=4, area="Dadar")
        self.send("s", "request", "s", quantity=3, area="Dadar")
        reserve(Store(self.db, "relief"), "trip")
        payload = {"job_id": "trip", "candidates": ["a", "b"]}
        tick = {k.removesuffix(".$"): payload[v[2:]] if k.endswith(".$") else v
                for k, v in states[flow["StartAt"]]["Parameters"].items()}

        def invoke(command):
            output = namespace["handler"](command, None)
            self.assertTrue(output["accepted"], output)
            return output["result"]

        def decide(result):
            for choice in states["Decide"]["Choices"][1:]:
                value = result[choice["Variable"].split(".")[-1]]
                if "IsNull" in choice:
                    matches = (value is None) == choice["IsNull"]
                else:
                    matches = value == choice["StringEquals"]
                if matches:
                    return choice["Next"]
            return states["Decide"]["Default"]

        with patch("time.time", return_value=1700000000) as clock:
            first = invoke(tick)
            self.assertEqual(decide(first), "WaitForReply")
            clock.return_value = first["deadline"]
            self.assertEqual(invoke(tick)["volunteer"], "b")
            for action, actor in [("accept", "b"), ("pickup", "b"), ("deliver", "b"), ("verify", "s")]:
                invoke(dict(operation="delivery", job_id="trip", action=action, actor=actor))
            self.assertEqual(decide(invoke(tick)), "Verified")
            self.assertEqual(self.read("stock#d"), 1)
            self.assertFalse(namespace["handler"](dict(tick, job_id="missing"), None)["accepted"])

    @patch.dict(os.environ, TABLE="relief", AWS_DEFAULT_REGION="ap-south-1")
    def test_artifact(self):
        namespace = {}
        code = stack.build()["Resources"]["Commands"]["Properties"]["Code"]["ZipFile"]
        exec(compile(code, "index.py", "exec"), namespace)
        handler = namespace["handler"]
        command = dict(event_id="test", actor="donor", action="donate", quantity=3)
        for _ in range(2):
            self.assertEqual(handler(command, None), {"accepted": True, "result": 3})
        self.assertFalse(handler(dict(command, quantity=4), None)["accepted"])
        self.assertEqual(self.read("stock#donor"), 3)
