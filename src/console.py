"""Single-coordinator sandbox with synthetic actors and area-based distances."""
import time
from threading import RLock

from .delivery import delivery
from .inbox import Inbox
from .approval import may_verify, proposal
from .matching import reserve, snapshot, unpack
from .store import Store

from .geography import POINTS, ROUTES


class Console:
    def __init__(self, db):
        db.create_table(TableName="sandbox", BillingMode="PAY_PER_REQUEST",
                        KeySchema=[dict(AttributeName="pk", KeyType="HASH")],
                        AttributeDefinitions=[dict(AttributeName="pk", AttributeType="S")])
        self.store = Store(db, "sandbox")
        self.lock = RLock()
        self.roster = {f"V-{101+i}": area for i, area in enumerate(POINTS)}
        self.offline = set()
        self.seen = {}
        self.sequence = 100
        self.revision = 0
        self.inbox = Inbox(self)

    def seed(self):
        for start, end, count, steps in [
                ("Borivali", "Malad", 48, 4), ("Andheri", "Bandra", 32, 4),
                ("Thane", "Powai", 60, 4), ("Dadar", "Kurla", 28, 3),
                ("Malad", "Andheri", 42, 2), ("Bandra", "Dadar", 18, 1),
                ("Powai", "Goregaon", 36, 0)]:
            self.add("donate", start, count)
            self.add("request", end, count, "today")
            job = self.match()
            for action in ["accept", "pickup", "deliver", "verify"][:steps]:
                self.advance(job, action)
        for area, count, urgency in [("Kurla", 55, "urgent"), ("Dadar", 30, "today"),
                                     ("Thane", 40, "urgent"), ("Malad", 26, "normal")]:
            if area == "Kurla":
                self.sequence += 1
                self.inbox.post("seed-kurla", "kurla", "हमें कुर्ला में तुरंत ५५ कंबल चाहिए", record_id=f"S-{self.sequence}")
            else:
                self.add("request", area, count, urgency)
        for area, count in [("Andheri", 64), ("Powai", 35), ("Malad", 28), ("Dadar", 40)]:
            if area == "Andheri":
                self.sequence += 1
                self.inbox.post("seed-andheri", "andheri", "I can donate 64 blankets in Andheri", record_id=f"D-{self.sequence}")
            else:
                self.add("donate", area, count)
        self.inbox.post("seed-volunteer", "volunteer", "Any active pickups?")
        self.inbox.post("seed-powai", "powai", "Mere paas 5 ya 6 kambal hain")

    def add(self, kind, area, quantity, urgency=None):
        if area not in POINTS or kind not in ("donate", "request"):
            raise ValueError("Choose a supported area and record type")
        if type(quantity) is not int or not 1 <= quantity <= 999999:
            raise ValueError("Enter 1 to 999999 blankets")
        self.sequence += 1
        name = ("D-" if kind == "donate" else "S-") + str(self.sequence)
        self.store.apply(name, kind, name, area=area, quantity=quantity, urgency=urgency)
        return name

    def records(self):
        return unpack(snapshot(self.store))

    def preview(self, data):
        free = sum(not data.get("active#" + v) for v in self.roster.keys() - self.offline)
        return proposal(data, ROUTES, free)

    def match(self):
        plan = self.preview(self.records())
        if not plan:
            raise ValueError("No compatible stock and demand remain")
        if not plan["allowed"]:
            raise ValueError("Cedar denied allocation. Check volunteer availability and quantities.")
        self.sequence += 1
        job = reserve(self.store, "BC-" + str(self.sequence), ROUTES)
        if not job:
            raise ValueError("No compatible stock and demand remain")
        area = self.records()["jobs#" + job]["pickup"]
        roster = sorted(self.roster.keys() - self.offline,
                        key=lambda v: (ROUTES.get((self.roster[v], area), 0), v))
        delivery(self.store, job, candidates=roster)
        return job

    def advance(self, job, action):
        item = self.records().get("jobs#" + job)
        if not item or action not in ("accept", "decline", "pickup", "deliver", "verify", "verify_volunteer", "cancel"):
            raise ValueError("Invalid delivery update")
        if action in ("verify", "verify_volunteer"):
            if not may_verify(job, item, volunteer=action == "verify_volunteer"):
                raise ValueError("Cedar denied verification. Only the receiving shelter can confirm receipt.")
        actor = {"verify": item["shelter"], "cancel": "coordinator"}.get(action, item["volunteer"])
        delivery(self.store, job, action, actor, unavailable=self.offline)

    def refresh(self):
        data = self.records()
        for key, item in data.items():
            if key.startswith("jobs#") and (item["workflow"]["deadline"] or float("inf")) <= time.time():
                delivery(self.store, key[5:], unavailable=self.offline)
                self.revision += 1
        return self.records()

    def update(self, command):
        with self.lock:
            token = command["id"]
            if not isinstance(token, str) or not 1 <= len(token) <= 64:
                raise ValueError("Invalid operation")
            if token in self.seen:
                if self.seen[token] != command:
                    raise ValueError("Repeated operation ID")
                return
            data = self.refresh()
            if command["revision"] != self.revision:
                raise ValueError("Records changed. Refresh and try again.")
            action = command["action"]
            if action in ("inbound", "reply"):
                self.inbox.post("demo-" + token, command["contact"], command["body"], action == "reply")
            elif action == "match":
                self.match()
            elif action in ("donate", "request"):
                self.add(action, command["area"], command["quantity"],
                         command.get("urgency") if action == "request" else None)
            elif action == "availability":
                actor = command["actor"]
                if actor not in self.roster or data.get("active#" + actor):
                    raise ValueError("Volunteer is unavailable")
                self.offline.symmetric_difference_update([actor])
            else:
                self.advance(command["job"], action)
            self.seen[token] = command.copy()
            self.revision += 1

    def view(self, refresh=True):
        with self.lock:
            data = self.refresh() if refresh else self.records()
            result = dict(revision=self.revision, areas=POINTS, jobs=[], entries=[], volunteers=[],
                          proposal=self.preview(data), inbox=list(self.inbox.threads.values()))
            for key, item in sorted(data.items(), reverse=True):
                if key.startswith("jobs#"):
                    flow = item["workflow"]
                    result["jobs"].append(dict(id=key[5:], donor=item["donor"], shelter=item["shelter"], **{k: item[k] for k in
                        ("status", "volunteer", "count", "pickup", "dropoff", "urgency")},
                        deadline=flow["deadline"], history=flow["history"], review=flow.get("review")))
                if key.startswith("event#") and item["command"][0] in ("donate", "request"):
                    kind, actor, _, _, _, count = item["command"]
                    pool = "stock#" if kind == "donate" else "needs#"
                    result["entries"].append(dict(id=actor, kind=kind, count=count,
                        left=data[pool + actor], **item["attributes"]))
            for actor, area in self.roster.items():
                result["volunteers"].append(dict(id=actor, area=area, job=data.get("active#" + actor),
                                                    offline=actor in self.offline))
            return result
