"""Atomic persistence for trusted, authorized relief commands."""
import json
import random
import time

from .relief import Relief


def address(table, key):
    return {"TableName": table, "Key": {"pk": {"S": key}}}


def put(table, key, old, value):
    version = old.get("revision", {}).get("N")
    item = {**address(table, key)["Key"],
            "revision": {"N": str(int(version or 0) + 1)},
            "body": {"S": json.dumps(value)}}
    write = {"TableName": table, "Item": item,
             "ConditionExpression": "attribute_not_exists(pk)"}
    if version:
        write.update(ConditionExpression="revision = :prior",
                     ExpressionAttributeValues={":prior": {"N": version}})
    return {"Put": write}


class Store:
    def __init__(self, client, table):
        self.db, self.table = client, table

    def apply(self, event_id, action, actor, job_id="", *, donor="", shelter="", quantity=0,
              area=None, urgency=None):
        attributes = {}
        if urgency is not None:
            if action not in ("donate", "request") or urgency not in ("urgent", "today", "normal"):
                raise ValueError("Invalid urgency")
            attributes["urgency"] = urgency
        if area is not None:
            if action not in ("donate", "request") or area not in (
                    "Mumbai", "Andheri", "Bandra", "Dadar", "Kurla", "Borivali", "Malad",
                    "Powai", "Goregaon", "Thane", "Delhi", "Pune", "Navi Mumbai"):
                raise ValueError("Invalid area")
            attributes["area"] = area
        payload = [action, actor, job_id, donor, shelter, quantity]
        if type(quantity) is not int or not 0 <= quantity <= 1000000:
            raise ValueError("Invalid quantity")
        for field in [event_id, *payload[:-1]]:
            if not isinstance(field, str) or len(field) > 200:
                raise ValueError("Invalid identifier")
        if action == "donate":
            rows = [("stock", actor)]
        elif action == "request":
            rows = [("needs", actor)]
        elif action == "match" and donor and shelter:
            rows = [("stock", donor), ("needs", shelter), ("jobs", event_id)]
        elif action in ("accept", "decline", "pickup", "deliver", "verify") and job_id:
            rows = [("jobs", job_id)]
        else:
            raise ValueError("Unknown action or missing identifier")
        keys = ["event#" + event_id] + [kind + "#" + name for kind, name in rows]
        for attempt in range(7):
            try:
                return self._commit(keys, rows, event_id, payload, attributes)
            except self.db.exceptions.TransactionCanceledException as exc:
                codes = {r.get("Code") for r in exc.response.get("CancellationReasons", [])}
                if attempt == 6 or codes - {"None", "ConditionalCheckFailed", "TransactionConflict"}:
                    raise
                time.sleep(random.uniform(0, 0.01 * 2**attempt))

    def _commit(self, keys, rows, event_id, payload, attributes):
        response = self.db.transact_get_items(TransactItems=[
            {"Get": address(self.table, key)} for key in keys])
        old = [r.get("Item", {}) for r in response["Responses"]]
        if old[0]:
            receipt = json.loads(old[0]["body"]["S"])
            if receipt["command"] != payload or receipt.get("attributes", {}) != attributes:
                raise ValueError("Event ID reused with different content")
            return receipt["result"]

        model = Relief()
        for (kind, name), item in zip(rows, old[1:]):
            if item:
                value = json.loads(item["body"]["S"])
                if kind == "jobs":
                    value["declined"] = set(value["declined"])
                getattr(model, kind)[name] = value
        action, actor, job_id, donor, shelter, quantity = payload
        if job_id and rows == [("jobs", job_id)] and job_id not in model.jobs:
            raise ValueError("Unknown job")
        if job_id in model.jobs and "workflow" in model.jobs[job_id]:
            raise ValueError("Use delivery workflow for this job")
        result = model.apply(event_id, action, actor, job_id, donor=donor,
                             shelter=shelter, quantity=quantity)
        slot = []
        if action == "accept":
            key = "active#" + actor
            prior = self.db.get_item(**address(self.table, key), ConsistentRead=True).get("Item", {})
            if prior:
                previous = json.loads(prior["body"]["S"])
                if previous and previous != job_id:
                    item = self.db.get_item(**address(self.table, "jobs#" + previous),
                                            ConsistentRead=True).get("Item")
                    if not item or json.loads(item["body"]["S"])["status"] != "verified":
                        raise ValueError("Volunteer already assigned")
            slot.append(put(self.table, key, prior, job_id))
        values = [{"command": payload, "result": result}]
        if attributes:
            values[0]["attributes"] = attributes
        for kind, name in rows:
            value = getattr(model, kind)[name]
            if kind == "jobs":
                value["declined"] = sorted(value["declined"])
            values.append(value)
        self.db.transact_write_items(TransactItems=slot + [
            put(self.table, key, prior, value)
            for key, prior, value in zip(keys, old, values)])
        return result
