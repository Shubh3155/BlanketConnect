"""Run the local synthetic console with python dashboard.py."""
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from requests import RequestException

import boto3
from moto import mock_aws

from src.console import Console, ROUTES
from src.outlook import plan
from src.weather import Weather
from src.geography import RoadRouter
from src.tracking import Tracking
from time import monotonic


ROOT = Path(__file__).parent / "dashboard"
PORT = int(os.getenv("BC_PORT", "8876"))
ORIGIN = f"http://localhost:{PORT}"


class Auth:
    def __init__(self):
        self.config = {}
        values = [os.getenv("BC_" + key) for key in ("ISSUER", "CLIENT", "DOMAIN")]
        if any(values):
            import jwt
            if not all(values) or not all(values[i].startswith("https://") for i in (0, 2)):
                raise ValueError("Set BC_ISSUER, BC_CLIENT and BC_DOMAIN together using HTTPS")
            self.issuer, client, domain = values
            self.config = dict(client=client, domain=domain.rstrip("/"))
            self.keys = jwt.PyJWKClient(self.issuer + "/.well-known/jwks.json")

    def allowed(self, header):
        if not self.config:
            return True
        import jwt
        if not header.startswith("Bearer "):
            return False
        try:
            token = header[7:]
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["RS256"], issuer=self.issuer,
                                options={"require": ["exp", "sub"], "verify_aud": False})
            groups = claims.get("cognito:groups", [])
            return (claims.get("token_use") == "access" and claims.get("client_id") == self.config["client"]
                    and isinstance(groups, list) and "coordinators" in groups)
        except (jwt.PyJWTError, ValueError, TypeError):
            return False


class DashboardServer(ThreadingHTTPServer):
    last_sweep = 0

    def service_actions(self):
        if monotonic() - self.last_sweep > 5:
            self.last_sweep = monotonic()
            self.tracking.prune()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, data, status=200, mime="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Permissions-Policy", "geolocation=(self)")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self, write):
        if self.headers.get("Host") not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
            return self.respond({}, 403)
        path = urlsplit(self.path).path
        if path == "/config" and not write:
            return self.respond(self.server.auth.config)
        if path in ("/gps", "/positions", "/invite", "/revoke"):
            return self.location_request(path, write)
        if path == "/api" or (path in ("/outlook", "/route") and not write):
            if not self.server.auth.allowed(self.headers.get("Authorization", "")):
                return self.respond({}, 401)
            if path == "/route":
                args = parse_qs(urlsplit(self.path).query)
                try:
                    return self.respond(self.server.router.route(args["from"][0], args["to"][0]))
                except (RequestException, KeyError, IndexError, TypeError, ValueError):
                    return self.respond({"error": "Road preview unavailable"}, 503)
            if path == "/outlook":
                args = parse_qs(urlsplit(self.path).query)
                try:
                    drop = int(args.get("drop", ["0"])[0])
                    weather = self.server.weather.get(args.get("source", ["demo"])[0])
                    view = self.server.app.view(refresh=False)
                    def scenario(delta):
                        return plan(view["entries"], view["volunteers"], ROUTES,
                                    weather["temperatures"], delta)
                    result = dict(weather=weather, baseline=scenario(0), scenario=scenario(drop),
                                  revision=view["revision"], drop=drop)
                except (RequestException, KeyError, TypeError, ValueError):
                    return self.respond({"error": "Forecast unavailable. Try the demo weather."}, 400)
                return self.respond(result)
            if write:
                origin = "http://" + self.headers["Host"]
                if self.headers.get("Origin") != origin or self.headers.get("Content-Type") != "application/json":
                    return self.respond({}, 403)
                try:
                    size = int(self.headers.get("Content-Length", 0))
                    if not 0 < size <= 4096:
                        raise ValueError("Invalid request length")
                    self.server.app.update(json.loads(self.rfile.read(size)))
                except (KeyError, TypeError, ValueError) as error:
                    return self.respond({"error": str(error)}, 400)
            return self.respond(dict(self.server.app.view(), outlookEnabled=True, gpsEnabled=True))
        if not write and path in ("/", "/app.js", "/style.css", "/login.js",
                                  "/volunteer.html", "/volunteer.js", "/sharing.mjs",
                                  "/map.js", "/inbox.js", "/vendor/leaflet.js", "/vendor/leaflet.css"):
            file = ROOT / (path[1:] or "index.html")
            if file.is_file():
                return self.respond(file.read_bytes(), mime="text/javascript" if path.endswith((".js", ".mjs"))
                                    else mimetypes.guess_type(file.name)[0])
        self.respond({}, 404)

    def location_request(self, path, write):
        tracker = self.server.tracking
        owner = self.headers.get("X-Map-Session", "")
        if path != "/gps":
            if not 32 <= len(owner) <= 80 or not self.server.auth.allowed(self.headers.get("Authorization", "")):
                return self.respond({}, 401)
        if path == "/positions" and not write:
            return self.respond(tracker.visible(owner))
        if (not write or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("Content-Type") != "application/json"):
            return self.respond({}, 403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1024:
                return self.respond({}, 400)
            data = json.loads(self.rfile.read(size))
            if path == "/gps":
                return self.respond(tracker.receive(data))
            if path == "/invite":
                return self.respond(tracker.invite(owner, data["job"]))
            if path == "/revoke":
                tracker.revoke(owner, data["job"])
                return self.respond({})
        except (ValueError, KeyError, TypeError, OverflowError):
            pass
        self.respond({"error": "Invalid or expired sharing session"}, 400)

    def do_GET(self):
        self.handle_request(False)

    def do_POST(self):
        self.handle_request(True)


if __name__ == "__main__":
    with mock_aws(), DashboardServer(("127.0.0.1", PORT), Handler) as server:
        server.auth = Auth()
        server.weather = Weather()
        server.router = RoadRouter()
        server.app = Console(boto3.client("dynamodb", region_name="ap-south-1"))
        server.app.seed()
        server.tracking = Tracking(server.app)
        print(ORIGIN, flush=True)
        server.serve_forever()
