"""Short-lived, opt-in trip positions for the loopback coordinator."""
from math import isfinite
from secrets import token_urlsafe
from time import time

from .store import address
import json


class Tracking:
    def __init__(self, console):
        self.console = console
        self.sessions = {}

    def job(self, job_id):
        store = self.console.store
        row = store.db.get_item(**address(store.table, "jobs#" + job_id), ConsistentRead=True).get("Item")
        if row:
            job = json.loads(row["body"]["S"])
            if (job["status"] in ("assigned", "in_transit") and job["volunteer"]
                    and (job.get("workflow", {}).get("deadline") or 0) > time()):
                return job
        return None

    def prune(self):
        with self.console.lock:
            for token, s in list(self.sessions.items()):
                if time() >= s["expires"]:
                    del self.sessions[token]
                    continue
                job = self.job(s["job"])
                if not job or job["volunteer"] != s["volunteer"]:
                    del self.sessions[token]

    def invite(self, owner, job_id):
        with self.console.lock:
            job = self.job(job_id)
            if not job or not owner:
                raise ValueError("An active assignment is required")
            for token, s in list(self.sessions.items()):
                if s["job"] == job_id:
                    del self.sessions[token]
            token = token_urlsafe(32)
            self.sessions[token] = dict(job=job_id, volunteer=job["volunteer"], owner=owner,
                                        expires=time()+300, point=None, seq=0)
            return dict(token=token, job=job_id, volunteer=job["volunteer"])

    def receive(self, data):
        with self.console.lock:
            self.prune()
            key = data["token"]
            s = self.sessions.get(key)
            if not s:
                raise ValueError("Sharing link has expired")
            action = data["action"]
            if action == "stop":
                del self.sessions[key]
                return {}
            if action == "info":
                return dict(job=s["job"], volunteer=s["volunteer"])
            if action != "position" or data.get("consent") is not True:
                raise ValueError("Consent required")
            lat, lon, accuracy = data["lat"], data["lon"], data["accuracy"]
            if (any(type(n) not in (int, float) or not isfinite(n) for n in (lat, lon, accuracy))
                    or not -90 <= lat <= 90 or not -180 <= lon <= 180 or not 0 <= accuracy <= 50000
                    or type(data["seq"]) is not int or data["seq"] <= s["seq"]):
                raise ValueError("Invalid or older position")
            s["seq"] = data["seq"]
            now = time()
            s["point"] = dict(lat=round(lat, 3), lon=round(lon, 3), accuracy=round(accuracy)+80,
                              received=now)
            s["expires"] = now + 90
            return {"accepted": True}

    def visible(self, owner):
        with self.console.lock:
            self.prune()
            return [dict(job=s["job"], volunteer=s["volunteer"], **s["point"],
                         age=int(time()-s["point"]["received"]))
                    for s in self.sessions.values() if s["owner"] == owner and s["point"]]

    def revoke(self, owner, job_id):
        with self.console.lock:
            for token, s in list(self.sessions.items()):
                if s["owner"] == owner and s["job"] == job_id:
                    del self.sessions[token]
