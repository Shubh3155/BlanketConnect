import os
from unittest.mock import patch
import test_store
import stack


class Deployment(test_store.TableFixture):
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
