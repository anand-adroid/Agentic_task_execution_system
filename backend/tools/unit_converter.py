"""Unit converter for length, weight, temperature, and data sizes."""

import re
from typing import Any

from .base import BaseTool, ToolResult

# Conversion factors to a common base unit per category.
# Length -> metres
_LENGTH = {
    "mm": 0.001, "millimetre": 0.001, "millimeter": 0.001,
    "cm": 0.01, "centimetre": 0.01, "centimeter": 0.01,
    "m": 1.0, "metre": 1.0, "meter": 1.0,
    "km": 1000.0, "kilometre": 1000.0, "kilometer": 1000.0,
    "in": 0.0254, "inch": 0.0254, "inches": 0.0254,
    "ft": 0.3048, "foot": 0.3048, "feet": 0.3048,
    "yd": 0.9144, "yard": 0.9144, "yards": 0.9144,
    "mi": 1609.344, "mile": 1609.344, "miles": 1609.344,
}

# Weight -> grams
_WEIGHT = {
    "mg": 0.001, "milligram": 0.001,
    "g": 1.0, "gram": 1.0, "grams": 1.0,
    "kg": 1000.0, "kilogram": 1000.0, "kilograms": 1000.0,
    "oz": 28.3495, "ounce": 28.3495, "ounces": 28.3495,
    "lb": 453.592, "pound": 453.592, "pounds": 453.592,
    "ton": 907185.0, "tons": 907185.0,
    "tonne": 1_000_000.0, "tonnes": 1_000_000.0,
}

# Data size -> bytes
_DATA = {
    "b": 1, "byte": 1, "bytes": 1,
    "kb": 1024, "kilobyte": 1024, "kilobytes": 1024,
    "mb": 1024 ** 2, "megabyte": 1024 ** 2, "megabytes": 1024 ** 2,
    "gb": 1024 ** 3, "gigabyte": 1024 ** 3, "gigabytes": 1024 ** 3,
    "tb": 1024 ** 4, "terabyte": 1024 ** 4, "terabytes": 1024 ** 4,
}

# Temperature units (handled via formulas, not ratio)
_TEMP_UNITS = {"c", "celsius", "f", "fahrenheit", "k", "kelvin"}

# Combined lookup: unit_name -> (category, factor_to_base)
_UNIT_MAP: dict[str, tuple[str, float]] = {}
for _unit, _factor in _LENGTH.items():
    _UNIT_MAP[_unit] = ("length", _factor)
for _unit, _factor in _WEIGHT.items():
    _UNIT_MAP[_unit] = ("weight", _factor)
for _unit, _factor in _DATA.items():
    _UNIT_MAP[_unit] = ("data", _factor)
for _unit in _TEMP_UNITS:
    _UNIT_MAP[_unit] = ("temperature", 0.0)  # factor unused for temp


# Regex to parse "100 km to miles", "convert 72 fahrenheit to celsius",
# "change 4.6 yard to km", etc.
_CONVERT_RE = re.compile(
    r"(?:(?:convert|change)\s+)?"
    r"(-?[\d,]+\.?\d*)"
    r"\s*"
    r"([a-zA-Z]+)"
    r"\s+(?:to|in|into)\s+"
    r"([a-zA-Z]+)",
    re.IGNORECASE,
)


def _normalise_unit(raw: str) -> str:
    """Lowercase + strip trailing 's' so 'kilometers' matches 'kilometer'."""
    u = raw.lower().strip()
    if u in _UNIT_MAP:
        return u
    # Try without trailing 's'
    if u.endswith("s") and u[:-1] in _UNIT_MAP:
        return u[:-1]
    return u


def _convert_temperature(value: float, from_u: str, to_u: str) -> float:
    """Convert between Celsius, Fahrenheit, and Kelvin."""
    # Normalise to single-letter keys
    f = from_u[0]  # c, f, or k
    t = to_u[0]

    if f == t:
        return value

    # Convert to Celsius first
    if f == "f":
        c = (value - 32) * 5 / 9
    elif f == "k":
        c = value - 273.15
    else:
        c = value

    # Convert from Celsius to target
    if t == "f":
        return c * 9 / 5 + 32
    elif t == "k":
        return c + 273.15
    return c


class UnitConverterTool(BaseTool):
    name = "UnitConverterTool"
    description = (
        "Converts between units of measurement: length (km, miles, m, ft), "
        "weight (kg, lb, oz, g), temperature (C, F, K), and data size "
        "(KB, MB, GB, TB). Example: '100 km to miles'"
    )
    keywords = [
        "convert", "change", "conversion", "unit", "units",
        "km", "miles", "meters", "feet", "inches", "yard", "yards",
        "kg", "pounds", "ounces", "grams",
        "celsius", "fahrenheit", "kelvin", "temperature",
        "kb", "mb", "gb", "tb", "bytes",
    ]

    def execute(self, task_input: str) -> ToolResult:
        if not task_input or not task_input.strip():
            return ToolResult(
                success=False,
                output=None,
                error="Empty input. Example: 'convert 100 km to miles'",
            )

        match = _CONVERT_RE.search(task_input)
        if not match:
            return ToolResult(
                success=False,
                output=None,
                error=(
                    "Could not parse a conversion request. "
                    "Expected format: '<value> <unit> to <unit>' "
                    "(e.g. '100 km to miles', '72 fahrenheit to celsius')."
                ),
            )

        raw_value, raw_from, raw_to = match.groups()
        # Parse numeric value (strip commas)
        try:
            value = float(raw_value.replace(",", ""))
        except ValueError:
            return ToolResult(
                success=False, output=None,
                error=f"Invalid number: '{raw_value}'",
            )

        from_unit = _normalise_unit(raw_from)
        to_unit = _normalise_unit(raw_to)

        # Validate both units are recognised
        if from_unit not in _UNIT_MAP:
            return ToolResult(
                success=False, output=None,
                error=f"Unknown unit: '{raw_from}'. Supported: length, weight, temperature, data size.",
            )
        if to_unit not in _UNIT_MAP:
            return ToolResult(
                success=False, output=None,
                error=f"Unknown unit: '{raw_to}'. Supported: length, weight, temperature, data size.",
            )

        from_cat, from_factor = _UNIT_MAP[from_unit]
        to_cat, to_factor = _UNIT_MAP[to_unit]

        if from_cat != to_cat:
            return ToolResult(
                success=False, output=None,
                error=(
                    f"Cannot convert between {from_cat} ({raw_from}) "
                    f"and {to_cat} ({raw_to}). Units must be in the same category."
                ),
            )

        # Temperature uses formulas, not ratios
        if from_cat == "temperature":
            result = _convert_temperature(value, from_unit, to_unit)
            result = round(result, 2)
            return ToolResult(
                success=True,
                output=f"{value} {raw_from} = {result} {raw_to}",
                metadata={
                    "from": raw_from, "to": raw_to,
                    "value": value, "result": result,
                    "category": "temperature",
                },
            )

        # Standard ratio-based conversion
        base_value = value * from_factor
        result = base_value / to_factor
        result = round(result, 6)

        return ToolResult(
            success=True,
            output=f"{value} {raw_from} = {result} {raw_to}",
            metadata={
                "from": raw_from, "to": raw_to,
                "value": value, "result": result,
                "category": from_cat,
            },
        )
