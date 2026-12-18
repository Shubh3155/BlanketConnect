"""Evaluate local Cedar policies against server-derived sandbox facts."""
from pathlib import Path

from cedarpy import PolicySet, is_authorized

from .matching import candidates


POLICY = PolicySet.from_str(Path(__file__).with_name("relief.cedar").read_text(encoding="utf8"))


def allowed(principal, action, resource, context):
    request = dict(principal=principal, action=f'Action::"{action}"',
                   resource=resource, context=context)
    return bool(is_authorized(request, POLICY, []).allowed)


def may_verify(job_id, job, volunteer=False):
    principal = 'Volunteer::"' + str(job["volunteer"]) + '"' if volunteer else 'Shelter::"' + job["shelter"] + '"'
    return allowed(principal, "verify", f'Delivery::"{job_id}"', {
        "awaiting": job["status"] == "awaiting_receipt",
        "destination": {"__entity": {"type": "Shelter", "id": job["shelter"]}}
    })


def proposal(data, routes, available):
    pairs = list(candidates(data, routes))
    if not pairs:
        return None
    rank, stock, needs, job = min(pairs)
    nearest = min(pairs, key=lambda pair: (pair[0][1], pair[0]))[3]
    facts = dict(available=available, count=job["count"], stock=data[stock], need=data[needs])
    approved = allowed('Role::"coordinator"', "reserve", f'Allocation::"{job["shelter"]}"', facts)
    return dict(**facts, pickup=job["pickup"], dropoff=job["dropoff"], urgency=job["urgency"],
                donor=job["donor"], shelter=job["shelter"], allowed=approved,
                nearest=dict(area=nearest["dropoff"], urgency=nearest["urgency"], count=nearest["count"]),
                alternatives=len(pairs))
