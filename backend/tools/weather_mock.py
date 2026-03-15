"""Mock weather tool. Uses a hash of the city name to generate
deterministic data (same city = same result, good for tests)."""

import hashlib
import re

from .base import BaseTool, ToolResult

_CONDITIONS = [
    "Sunny", "Partly Cloudy", "Cloudy", "Overcast",
    "Light Rain", "Heavy Rain", "Thunderstorm",
    "Snow", "Foggy", "Windy", "Clear",
]


class WeatherMockTool(BaseTool):
    name = "WeatherMockTool"
    description = (
        "Returns mock weather information for a given city, including "
        "temperature, humidity, wind speed, and conditions."
    )
    keywords = [
        "weather", "temperature", "forecast", "climate",
        "rain", "sunny", "cloudy", "humidity", "wind",
    ]

    def execute(self, task_input: str) -> ToolResult:
        city = self._extract_city(task_input)
        if not city:
            return ToolResult(
                success=False,
                output=None,
                error="Could not determine a city from the input.",
            )

        weather = self._generate_weather(city)
        summary = (
            f"Weather in {city}: {weather['condition']}, "
            f"{weather['temperature_c']}°C ({weather['temperature_f']}°F), "
            f"Humidity {weather['humidity']}%, "
            f"Wind {weather['wind_speed_kmh']} km/h"
        )
        return ToolResult(
            success=True,
            output=summary,
            metadata={"city": city, **weather},
        )


    @staticmethod
    def _extract_city(task_input: str) -> str:
        """Try to pull a city name out of the input string."""
        match = re.search(
            r"(?i)(?:weather|forecast|temperature|climate)\s+(?:in|for|at|of)\s+(.+?)(?:\?|$)",
            task_input,
        )
        if match:
            return match.group(1).strip().title()

        # fallback: strip known words and see if anything is left
        cleaned = re.sub(
            r"(?i)(get|check|show|what(?:'s| is)(?: the)?|weather|forecast|temperature|"
            r"climate|rain|tell me(?: about)?|please|for|in|at|of|the)\b",
            "",
            task_input,
        )
        cleaned = cleaned.strip(" ?,.")
        return cleaned.title() if cleaned else ""

    @staticmethod
    def _generate_weather(city: str) -> dict:
        """Deterministic pseudo-random weather based on city name hash."""
        digest = hashlib.md5(city.lower().encode()).hexdigest()
        seed = int(digest[:8], 16)

        temp_c = (seed % 45) - 5          # -5 to 39 °C
        humidity = (seed >> 8) % 61 + 30   # 30–90 %
        wind = (seed >> 16) % 41           # 0–40 km/h
        condition = _CONDITIONS[seed % len(_CONDITIONS)]

        return {
            "condition": condition,
            "temperature_c": temp_c,
            "temperature_f": round(temp_c * 9 / 5 + 32, 1),
            "humidity": humidity,
            "wind_speed_kmh": wind,
        }
