"""
utils/api_weather.py
---------------------
Weather API module for Cyber-Steppe Runner.
Fetches live weather data from OpenWeatherMap and applies
gameplay effects based on current conditions.
"""

import copy
import requests
import requests.exceptions
from typing import Any

# Default / fallback weather data returned on any network failure
_DEFAULT_WEATHER: dict[str, Any] = {
    "condition": "Clear",
    "temperature": 20.0,
    "wind_speed": 0.0,
    "description": "clear sky",
    "is_default": True,
}

OWM_URL = "http://api.openweathermap.org/data/2.5/weather"


def get_weather(city: str, api_key: str) -> dict[str, Any]:
    """
    Requests current weather for *city* from OpenWeatherMap.

    Uses metric units and a 5-second timeout.  On any error (network,
    HTTP, bad JSON, etc.) returns default "Clear" data with
    ``is_default=True`` so the game can always start.

    Args:
        city:    City name to query (e.g. "Astana").
        api_key: OpenWeatherMap API key. Use "demo" to trigger the
                 fallback path intentionally.

    Returns:
        Dict with keys:
            condition   (str)   – main weather group, e.g. "Rain"
            temperature (float) – degrees Celsius
            wind_speed  (float) – m/s
            description (str)   – short human-readable description
            is_default  (bool)  – True when fallback data is used
    """
    # "demo" key or empty key → skip the network call
    if not api_key or api_key.lower() == "demo":
        result = copy.deepcopy(_DEFAULT_WEATHER)
        result["description"] = "offline mode (demo key)"
        return result

    try:
        response = requests.get(
            OWM_URL,
            params={"q": city, "appid": api_key, "units": "metric"},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()

        condition = data["weather"][0]["main"]          # e.g. "Rain"
        description = data["weather"][0]["description"] # e.g. "light rain"
        temperature = float(data["main"]["temp"])
        wind_speed = float(data["wind"].get("speed", 0.0))

        return {
            "condition": condition,
            "temperature": temperature,
            "wind_speed": wind_speed,
            "description": description,
            "is_default": False,
        }

    except requests.exceptions.Timeout as exc:
        print(f"[ERROR] get_weather: request timed out – {exc}")
    except requests.exceptions.ConnectionError as exc:
        print(f"[ERROR] get_weather: connection error – {exc}")
    except requests.exceptions.HTTPError as exc:
        print(f"[ERROR] get_weather: HTTP error – {exc}")
    except Exception as exc:
        print(f"[ERROR] get_weather: unexpected error – {exc}")

    return copy.deepcopy(_DEFAULT_WEATHER)


def apply_weather_effects(
    weather: dict[str, Any],
    settings: dict[str, Any]
) -> dict[str, Any]:
    """
    Modifies game *settings* in-place (on a copy) based on *weather*.

    Rules
    -----
    Rain / Drizzle  → base_speed *= 0.85, wet_ground = True
    Snow            → base_speed *= 0.75, gravity   *= 0.9, snow_effect = True
    Wind (>10 m/s)  → if wind_speed > 15 → base_speed *= 1.2
                       else              → base_speed *= 0.9
                       wind_direction = "strong"
    Thunderstorm    → base_speed *= 0.70, dark_sky = True
    Everything else → no change

    Args:
        weather:  Weather dict as returned by :func:`get_weather`.
        settings: Game settings dict loaded from settings.json.

    Returns:
        A modified copy of *settings* with weather effects applied.
    """
    modified: dict[str, Any] = copy.deepcopy(settings)
    condition: str = weather.get("condition", "Clear")
    wind_speed: float = float(weather.get("wind_speed", 0.0))

    if condition in ("Rain", "Drizzle"):
        modified["base_speed"] = modified["base_speed"] * 0.85
        modified["wet_ground"] = True

    elif condition == "Snow":
        modified["base_speed"] = modified["base_speed"] * 0.75
        modified["gravity"] = modified["gravity"] * 0.9
        modified["snow_effect"] = True

    elif condition == "Wind" or (condition == "Clear" and wind_speed > 10):
        # OpenWeatherMap rarely sends "Wind" as main; guard wind from any cond
        if wind_speed > 15:
            modified["base_speed"] = modified["base_speed"] * 1.2
        else:
            modified["base_speed"] = modified["base_speed"] * 0.9
        modified["wind_direction"] = "strong"

    elif condition == "Thunderstorm":
        modified["base_speed"] = modified["base_speed"] * 0.70
        modified["dark_sky"] = True

    # Clamp base_speed so it never accidentally exceeds max_speed
    modified["base_speed"] = min(
        modified["base_speed"], modified.get("max_speed", 20)
    )

    return modified
