"""Trusted local matching pass over a small development table."""
import json
from hashlib import sha256
from math import isfinite
from collections import Counter

from .store import put


PRIORITY = {"urgent": 0, "today": 1, None: 2, "normal": 2}


def cost(routes, start, end):
    if start == end:
        return 0
    value = routes.get((start, end))
    if type(value) in (int, float) and isfinite(value) and value > 0:
        return value
    return None


def snapshot(store):
    rows = {}
    options = dict(TableName=store.table, ConsistentRead=True)
    while True:
        page = store.db.scan(**options)
        for item in page["Items"]:
            rows[item["pk"]["S"]] = item
        if not page.get("LastEvaluatedKey"):
            return rows
        options["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def unpack(rows):
    return {key: json.loads(item["body"]["S"]) for key, item in rows.items()}


def candidates(data, routes):
    """Only use actors whose totals can be reconciled to individual receipts."""
    used = Counter()
    for key, job in data.items():
        if key.startswith("jobs#") and "offer" in job and job["status"] != "cancelled":
            for ref in ("offer", "request"):
                used[job[ref]] += job["count"]
    totals = Counter()
    lots = []
    for key, receipt in data.items():
        if not key.startswith("event#"):
            continue
        action, actor, _, _, _, quantity = receipt["command"]
        if action not in ("donate", "request"):
            continue
        pool = ("stock#" if action == "donate" else "needs#") + actor
        remaining = quantity - used[key]
        totals[pool] += remaining
        attrs = receipt.get("attributes", {})
        if remaining > 0 and attrs.get("area"):
            lots.append((pool, key, remaining, attrs))
    offers, requests = [], []
    for pool, key, count, attrs in lots:
        if totals[pool] == data.get(pool):
            target = offers if pool.startswith("stock#") else requests
            target.append((pool, key, count, attrs))
    for stock, offer, available, source in offers:
        for needs, request, wanted, dest in requests:
            pickup, dropoff = source["area"], dest["area"]
            distance = cost(routes, pickup, dropoff)
            if distance is None:
                continue
            count = min(available, wanted)
            urgency = dest.get("urgency")
            rank = (PRIORITY[urgency], distance, -count, request, offer)
            job = dict(donor=stock[6:], shelter=needs[6:], count=count, offer=offer,
                       request=request, pickup=pickup, dropoff=dropoff, urgency=urgency,
                       status="open", volunteer=None, declined=[])
            yield rank, stock, needs, job


def reserve(store, event_id, routes=None):
    """One stable operation ID per job. Return None if no eligible pair exists."""
    if not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 200:
        raise ValueError("Invalid matching operation ID")
    event, job_key = "event#" + event_id, "jobs#" + event_id
    command = ["auto_match", "system", "", "", "", 0]
    for attempt in range(5):
        # A paginated scan is not an atomic snapshot. Check both pool revisions
        # across the receipt scan, then condition the transaction on them.
        before = snapshot(store)
        rows = snapshot(store)
        data = unpack(rows)
        if event in data:
            if data[event]["command"] != command:
                raise ValueError("Event ID reused with different content")
            return data[event]["result"]
        if job_key in data:
            raise ValueError("Existing job without matching receipt")
        best = min(candidates(data, routes or {}), default=None)
        if best is None:
            return None
        _, stock, needs, job = best
        if any(before.get(key) != rows[key] for key in (stock, needs)):
            continue
        writes = {stock: data[stock] - job["count"], needs: data[needs] - job["count"],
                  job_key: job, event: {"command": command, "result": event_id}}
        try:
            store.db.transact_write_items(TransactItems=[
                put(store.table, key, rows.get(key, {}), value) for key, value in writes.items()])
            return event_id
        except store.db.exceptions.TransactionCanceledException as exc:
            reasons = {r.get("Code") for r in exc.response.get("CancellationReasons", [])}
            if attempt == 4 or reasons - {"None", "ConditionalCheckFailed", "TransactionConflict"}:
                raise
    raise RuntimeError("Inventory changed repeatedly; retry matching")


def dispatch(store, available, routes=None):
    """Assign open automatic jobs to explicitly opted-in volunteers."""
    data = unpack(snapshot(store))
    busy = {j["volunteer"] for key, j in data.items()
            if key.startswith("jobs#") and j["status"] not in ("open", "verified")}
    pending = sorted((PRIORITY[j["urgency"]], key[5:], j) for key, j in data.items()
                     if key.startswith("jobs#") and "offer" in j and j["status"] == "open")
    assigned = {}
    for _, job_id, job in pending:
        choices = []
        for actor, area in available.items():
            if actor in busy or actor in job["declined"] or actor in (job["donor"], job["shelter"]):
                continue
            distance = cost(routes or {}, area, job["pickup"])
            if distance is not None:
                choices.append((distance, actor))
        for _, actor in sorted(choices):
            digest = sha256(json.dumps([job_id, actor]).encode()).hexdigest()
            try:
                store.apply("assign:" + digest, "accept", actor, job_id)
            except ValueError as exc:
                if str(exc) in ("Volunteer already assigned", "Invalid actor or transition"):
                    continue
                raise
            busy.add(actor)
            assigned[job_id] = actor
            break
    return assigned
