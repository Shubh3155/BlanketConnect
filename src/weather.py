"""City-level Open-Meteo input. Only public Mumbai coordinates leave the host."""
from threading import Lock
from time import time

import requests

from .outlook import DEMO


class Weather:
    def __init__(self):
        self.lock = Lock()
        self.cached = None
        self.retry = 0

    def get(self, source):
        if source == "demo":
            return dict(source="demo", temperatures=DEMO, start=None)
        if source != "forecast":
            raise ValueError("Unknown weather source")
        with self.lock:
            now = int(time())
            if self.cached and now - self.cached["fetched"] < 1800 and now < self.cached["start"] + 3600:
                return self.cached
            if now < self.retry:
                raise ValueError("Forecast unavailable")
            self.retry = now + 60
            response = requests.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": 19.076, "longitude": 72.8777, "hourly": "temperature_2m",
                "timeformat": "unixtime", "temperature_unit": "celsius", "forecast_hours": 24},
                timeout=(3, 6))
            response.raise_for_status()
            data = response.json()
            hours = data["hourly"]["time"]
            values = data["hourly"]["temperature_2m"]
            if (data["hourly_units"]["temperature_2m"] != "°C" or len(hours) != 24
                    or hours != [hours[0]+3600*i for i in range(24)]
                    or not 0 <= now - hours[0] < 3600 or len(values) != 24
                    or not all(type(t) in (float, int) and -60 <= t <= 65 for t in values)):
                raise ValueError("Incomplete or stale forecast")
            self.cached = dict(source="forecast", temperatures=values, start=hours[0], fetched=now)
            return self.cached
