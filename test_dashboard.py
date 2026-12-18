import os
import time
import unittest
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from dashboard import Auth


class SignIn(unittest.TestCase):
    @patch.dict(os.environ, {"BC_ISSUER": "https://example.invalid/pool",
                            "BC_DOMAIN": "https://example.invalid", "BC_CLIENT": "app"})
    def test_coordinator(self):
        auth = Auth()
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        claims = {"iss": auth.issuer, "sub": "synthetic", "client_id": "app", "token_use": "access",
                  "cognito:groups": ["coordinators"], "exp": int(time.time()) + 60}

        def allowed(data):
            return auth.allowed("Bearer " + jwt.encode(data, private, algorithm="RS256"))

        with patch.object(auth.keys, "get_signing_key_from_jwt") as signing:
            signing.return_value.key = private.public_key()
            self.assertFalse(auth.allowed(""))
            self.assertTrue(allowed(claims))
            for change in [{"client_id": "other"}, {"token_use": "id"}, {"iss": "wrong"},
                           {"exp": 1}, {"cognito:groups": ["guest"]}]:
                self.assertFalse(allowed({**claims, **change}))

    @patch.dict(os.environ, {"BC_CLIENT": "app", "BC_ISSUER": "", "BC_DOMAIN": ""})
    def test_partial_configuration_fails_closed(self):
        with self.assertRaises(ValueError):
            Auth()
