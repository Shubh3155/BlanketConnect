"""Local, single-process blanket allocation model. Actors must be authenticated upstream."""
from threading import Lock


class Relief:
    def __init__(self):
        self.stock = {}
        self.needs = {}
        self.jobs = {}
        self._seen = {}
        self._lock = Lock()

    def apply(self, event_id, action, actor, job_id="", *, donor="", shelter="", quantity=0):
        """A match uses the event ID as its new job ID. Return the original result on retry."""
        if not all(isinstance(x, str) and x.strip() for x in (event_id, actor)):
            raise ValueError("Missing event or actor")
        if type(quantity) is not int:
            raise ValueError("Expected whole blankets")
        payload = action, actor, job_id, donor, shelter, quantity
        with self._lock:
            if event_id in self._seen:
                previous, result = self._seen[event_id]
                if previous != payload:
                    raise ValueError("Event ID reused with different content")
                return result
            if action in ("donate", "request"):
                if quantity <= 0:
                    raise ValueError("Expected positive quantity")
                pool = self.stock if action == "donate" else self.needs
                result = pool[actor] = pool.get(actor, 0) + quantity
            elif action == "match":
                count = min(self.stock.get(donor, 0), self.needs.get(shelter, 0))
                if count <= 0:
                    raise ValueError("No available match")
                self.stock[donor] -= count
                self.needs[shelter] -= count
                self.jobs[event_id] = dict(donor=donor, shelter=shelter, count=count,
                                           status="open", volunteer=None, declined=set())
                result = event_id
            else:
                job = self.jobs[job_id]
                status = job["status"]
                if action == "decline" and status == "open":
                    job["declined"].add(actor)
                elif action == "accept" and status == "open" and actor not in job["declined"]:
                    job.update(volunteer=actor, status="assigned")
                elif action == "pickup" and status == "assigned" and actor == job["volunteer"]:
                    job["status"] = "in_transit"
                elif action == "deliver" and status == "in_transit" and actor == job["volunteer"]:
                    job["status"] = "awaiting_receipt"
                elif action == "verify" and status == "awaiting_receipt" and actor == job["shelter"]:
                    job["status"] = "verified"
                else:
                    raise ValueError("Invalid actor or transition")
                result = job["status"]
            self._seen[event_id] = payload, result
            return result
