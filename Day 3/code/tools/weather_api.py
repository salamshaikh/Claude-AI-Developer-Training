"""External REST API integration: current weather from Open-Meteo.

Open-Meteo needs no API key, which keeps the classroom simple. Check its
terms of use before any commercial use (https://open-meteo.com). Endpoint
and parameter names were correct to the best of our knowledge in Dec 2026;
verify them in Open-Meteo's own docs before class.

Production habits shown here: an allow-list of inputs, a timeout, response
validation, and an offline fallback so a classroom without internet still works.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from common.config import DATA_DIR, OFFLINE_MODE

# Allow-list: Claude can only ask for these cities. No free-form URLs, ever.
CITIES = {
    "london": (51.5072, -0.1276), "manchester": (53.4808, -2.2426),
    "mumbai": (19.0760, 72.8777), "bengaluru": (12.9716, 77.5946),
    "new york": (40.7128, -74.0060), "nairobi": (-1.2921, 36.8219),
    "lagos": (6.5244, 3.3792), "dubai": (25.2048, 55.2708),
}
BASE_URL = "https://api.open-meteo.com/v1/forecast"


class WeatherError(ValueError):
    pass


def get_weather(city: str) -> dict:
    key = (city or "").strip().lower()
    if key not in CITIES:
        raise WeatherError(f"Unknown city '{city}'. Supported: {', '.join(sorted(CITIES))}")
    lat, lon = CITIES[key]

    if OFFLINE_MODE:
        return _offline(city)

    query = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,wind_speed_10m,weather_code",
    })
    try:
        with urllib.request.urlopen(f"{BASE_URL}?{query}", timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return _offline(city)

    current = data.get("current")
    if not isinstance(current, dict) or "temperature_2m" not in current:
        raise WeatherError("Weather service returned an unexpected response.")
    return {"city": city.title(), "source": "open-meteo.com (live)",
            "time": current.get("time"),
            "temperature_c": current.get("temperature_2m"),
            "wind_kmh": current.get("wind_speed_10m"),
            "weather_code": current.get("weather_code")}


def _offline(city: str) -> dict:
    with open(os.path.join(DATA_DIR, "weather_sample.json"), encoding="utf-8") as f:
        current = json.load(f)["current"]
    return {"city": city.title(), "source": "offline sample (not real data)",
            "time": current["time"], "temperature_c": current["temperature_2m"],
            "wind_kmh": current["wind_speed_10m"], "weather_code": current["weather_code"]}


if __name__ == "__main__":
    print(get_weather("London"))
