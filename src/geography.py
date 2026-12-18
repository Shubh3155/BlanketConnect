"""Public approximate district landmarks. Never geocode household locations."""
from functools import lru_cache
from math import asin, cos, radians, sin, sqrt
from threading import Lock
from time import monotonic

import requests


# Latitude, longitude. Representative Mumbai-area points, not pickup addresses.
POINTS = {
    "Borivali": (19.2291, 72.8574), "Malad": (19.1860, 72.8489),
    "Goregaon": (19.1646, 72.8493), "Andheri": (19.1197, 72.8464),
    "Powai": (19.1176, 72.9060), "Bandra": (19.0544, 72.8402),
    "Kurla": (19.0726, 72.8845), "Dadar": (19.0180, 72.8432),
    "Thane": (19.2183, 72.9781),
}


def km(a, b):
    lat, lon = map(radians, a)
    end, east = map(radians, b)
    h = sin((end-lat)/2)**2 + cos(lat)*cos(end)*sin((east-lon)/2)**2
    return round(12742 * asin(sqrt(min(1, h))), 3)


ROUTES = {(a, b): km(p, q) for a, p in POINTS.items() for b, q in POINTS.items() if a != b}


class RoadRouter:
    """On-demand driving preview. Serialize and limit calls to the public demo service."""
    def __init__(self):
        self.lock = Lock()
        self.next_call = 0

    def route(self, start, end):
        if (start, end) not in ROUTES:
            raise ValueError("Select two different supported areas")
        with self.lock:
            return self._fetch(start, end)

    @lru_cache(maxsize=72)
    def _fetch(self, start, end):
        if monotonic() < self.next_call:
            raise ValueError("Wait a moment before requesting another route")
        self.next_call = monotonic() + 1.1
        pair = ";".join(f"{POINTS[a][1]},{POINTS[a][0]}" for a in (start, end))
        res = requests.get("https://routing.openstreetmap.de/routed-car/route/v1/driving/" + pair,
                           params={"overview": "simplified", "geometries": "geojson"},
                           headers={"User-Agent": "BlanketConnect/1.0 (+https://github.com/Shubh3155/BlanketConnect)"},
                           timeout=(4, 8))
        res.raise_for_status()
        route = res.json()["routes"][0]
        points = route["geometry"]["coordinates"]
        if len(points) < 2 or not all(72 < x < 74 and 18 < y < 20 for x, y in points):
            raise ValueError("Invalid route geometry")
        return {"path": [[y, x] for x, y in points], "km": round(route["distance"]/1000, 1),
                "minutes": max(1, round(route["duration"]/60))}
