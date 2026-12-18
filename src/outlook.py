"""Read-only 24-hour planning scenario. No real weather alert or dispatch."""
from collections import Counter
from math import ceil, isfinite

# Synthetic populations potentially needing additional blankets, outside confirmed requests.
EXPOSURE = {"Borivali": 65, "Malad": 90, "Goregaon": 55, "Andheri": 75,
            "Powai": 45, "Bandra": 60, "Kurla": 160, "Dadar": 100, "Thane": 140}
DEMO = [23, 22, 21, 20, 20, 19, 19, 19, 20, 21, 23, 24,
        25, 26, 27, 28, 28, 27, 26, 25, 25, 24, 24, 23]


def plan(entries, volunteers, routes, temperatures, drop=0):
    if type(drop) is not int or not 0 <= drop <= 15:
        raise ValueError("Choose a drop from 0 to 15 degrees")
    if len(temperatures) != 24 or any(type(t) not in (int, float) or not isfinite(t)
                                     or not -60 <= t <= 65 for t in temperatures):
        raise ValueError("Expected 24 hourly temperatures in Celsius")
    temps = [round(t - drop, 1) for t in temperatures]
    # Scenario assumption: every degree below 18 adds 2% at the coldest hour.
    rate = min(0.5, round(max(0, 18 - min(temps)) * 0.02, 4))
    supply, confirmed = Counter(), Counter()
    demands = []
    for row in entries:
        area, n = row["area"], row["left"]
        if area not in EXPOSURE or type(n) is not int or n < 0:
            raise ValueError("Invalid area or outstanding quantity")
        if row["kind"] == "donate":
            supply[area] += n
        elif row["kind"] == "request" and n:
            confirmed[area] += n
            priority = {"urgent": 0, "today": 1}.get(row.get("urgency"), 2)
            demands.append((priority, -n, area))
    extra = {a: ceil(round(pop * rate, 6)) for a, pop in EXPOSURE.items()}
    demands.extend((3, -n, a) for a, n in extra.items() if n)
    free = {v["id"]: v["area"] for v in volunteers if not v["job"] and not v["offline"]}
    stock = sum(supply.values())
    covered, moves = Counter(), []
    for priority, negative, area in sorted(demands):
        need = -negative
        while need and free:
            choices = []
            for source, count in supply.items():
                distance = 0 if area == source else routes.get((source, area))
                if not count or distance is None:
                    continue
                for actor, start in free.items():
                    approach = 0 if start == source else routes.get((start, source))
                    if approach is not None:
                        choices.append((distance + approach, -count, source, actor))
            if not choices:
                break
            _, _, source, actor = min(choices)
            n = min(need, supply[source])
            moves.append(dict(pickup=source, dropoff=area, count=n, volunteer=actor,
                              reason=["Urgent", "Today", "Confirmed", "Forecast only"][priority]))
            del free[actor]
            supply[source] -= n
            covered[area] += n
            need -= n
    zones = [dict(area=a, exposure=pop, confirmed=confirmed[a], extra=extra[a],
                  need=confirmed[a]+extra[a], covered=covered[a],
                  gap=confirmed[a]+extra[a]-covered[a]) for a, pop in EXPOSURE.items()]
    demand = sum(confirmed.values()) + sum(extra.values())
    return dict(temps=temps, low=min(temps), hours=sum(t < 18 for t in temps), rate=rate,
                stock=stock, confirmed=sum(confirmed.values()), extra=sum(extra.values()),
                demand=demand, supplyGap=max(0, demand-stock), unassigned=demand-sum(covered.values()),
                moves=moves, zones=sorted(zones, key=lambda z: -z["need"]))
