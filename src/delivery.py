"""Coordinator-only delivery commands. Time comes from the worker, never a reply."""
import json
import time

from .store import address, put


LIMITS = {"offered": 300, "assigned": 1800, "in_transit": 7200, "awaiting_receipt": 3600}


def delivery(store, job_id, action="tick", actor="", candidates=None, *, unavailable=()):
    if not isinstance(job_id, str) or not job_id.strip() or len(job_id) > 200:
        raise ValueError("Invalid job")
    for attempt in range(6):
        try:
            return _advance(store, job_id, action, actor, candidates, int(time.time()), unavailable)
        except store.db.exceptions.TransactionCanceledException as exc:
            codes = {r.get("Code") for r in exc.response.get("CancellationReasons", [])}
            if attempt == 5 or codes - {"None", "ConditionalCheckFailed", "TransactionConflict"}:
                raise
            time.sleep(0.01 * 2**attempt)


def _advance(store, job_id, action, actor, candidates, now, unavailable):
    rows, writes = {}, {}

    def read(key):
        row = store.db.get_item(**address(store.table, key), ConsistentRead=True).get("Item", {})
        rows[key] = row
        return json.loads(row["body"]["S"]) if row else None

    key = "jobs#" + job_id
    job = read(key)
    if not job or "offer" not in job:
        raise ValueError("Expected an automatically reserved job")
    original = json.dumps(job, sort_keys=True)
    if "workflow" not in job:
        if action != "tick" or job["status"] != "open":
            raise ValueError("Start with an open job")
        if not isinstance(candidates, list) or len(candidates) > 20 or not all(
                isinstance(v, str) and v.strip() and len(v) <= 200 for v in candidates):
            raise ValueError("Provide up to 20 eligible volunteer IDs")
        excluded = {job["donor"], job["shelter"], *job["declined"]}
        job["workflow"] = {"remaining": [v for v in dict.fromkeys(candidates) if v not in excluded],
                           "history": []}
    flow = job["workflow"]
    status, volunteer = job["status"], job["volunteer"]

    def transition(state, reason):
        flow["history"].append([now, state, reason, job["volunteer"]])
        job["status"] = state
        flow["deadline"] = now + LIMITS[state] if state in LIMITS else None

    def release():
        if job["volunteer"]:
            slot = "active#" + job["volunteer"]
            if read(slot) != job_id:
                raise ValueError("Inconsistent volunteer lock")
            writes[slot] = None

    def offer(reason):
        release()
        job["volunteer"] = None
        while flow["remaining"]:
            candidate = flow["remaining"].pop(0)
            if candidate in unavailable:
                continue
            slot = "active#" + candidate
            active = read(slot)
            if active:
                prior = read("jobs#" + active)
                if not prior or prior["status"] != "verified":
                    continue
            writes[slot] = job_id
            job["volunteer"] = candidate
            transition("offered", reason)
            return
        transition("escalated", "no_available_volunteers")

    expired = flow.get("deadline") is not None and now >= flow["deadline"]
    if action == "tick":
        if status == "open":
            offer("start")
        elif expired and status in ("offered", "assigned"):
            flow["history"].append([now, status, "timeout", volunteer])
            offer("reassignment")
        elif expired:
            flow["review"] = status + "_overdue"
            transition(status, flow["review"])
            flow["deadline"] = None
    elif action == "cancel" and actor == "coordinator":
        if status != "cancelled":
            if status not in ("offered", "assigned", "escalated"):
                raise ValueError("Cannot cancel after pickup")
            release()
            for pool in ("stock#" + job["donor"], "needs#" + job["shelter"]):
                writes[pool] = read(pool) + job["count"]
            transition("cancelled", "coordinator")
            job["volunteer"] = None
    elif action == "verify" and actor == job["shelter"] and status == "awaiting_receipt":
        release()
        flow.pop("review", None)
        transition("verified", "shelter_receipt")
    elif actor and actor == volunteer:
        if expired and status in ("offered", "assigned"):
            raise ValueError("Response deadline passed")
        if action == "accept" and status == "offered":
            transition("assigned", "accepted")
        elif action == "decline" and status in ("offered", "assigned"):
            job["declined"].append(actor)
            offer("declined")
        elif action == "pickup" and status == "assigned":
            transition("in_transit", "pickup")
        elif action == "deliver" and status == "in_transit":
            flow.pop("review", None)
            transition("awaiting_receipt", "delivery")
        else:
            raise ValueError("Invalid delivery transition")
    else:
        raise ValueError("Invalid actor or transition")

    if json.dumps(job, sort_keys=True) != original:
        writes[key] = job
        store.db.transact_write_items(TransactItems=[
            put(store.table, name, rows[name], value) for name, value in writes.items()])
    return {"job_id": job_id, "status": job["status"], "volunteer": job["volunteer"],
            "review": flow.get("review"), "deadline": flow["deadline"]}
