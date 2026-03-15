"""Unit tests for individual tool implementations."""

import pytest

from backend.tools.text_processor import TextProcessorTool
from backend.tools.calculator import CalculatorTool
from backend.tools.weather_mock import WeatherMockTool
from backend.tools.unit_converter import UnitConverterTool


# --- TextProcessorTool ---


class TestTextProcessorTool:
    def setup_method(self):
        self.tool = TextProcessorTool()

    def test_uppercase(self):
        result = self.tool.execute("Convert hello world to uppercase")
        assert result.success
        assert result.output == "HELLO WORLD"

    def test_uppercase_two_words(self):
        """'upper case' (two words) should work the same as 'uppercase'."""
        result = self.tool.execute("convert hello to upper case")
        assert result.success
        assert result.output == "HELLO"

    def test_lowercase(self):
        result = self.tool.execute("Convert HELLO WORLD to lowercase")
        assert result.success
        assert result.output == "hello world"

    def test_lowercase_two_words(self):
        result = self.tool.execute("convert HELLO WORLD to lower case")
        assert result.success
        assert result.output == "hello world"

    def test_word_count(self):
        result = self.tool.execute("word count of the quick brown fox")
        assert result.success
        assert result.output == 4

    def test_reverse(self):
        result = self.tool.execute("reverse hello")
        assert result.success
        assert result.output == "olleh"

    def test_title_case(self):
        result = self.tool.execute("title case hello world")
        assert result.success
        assert result.output == "Hello World"

    def test_character_count(self):
        result = self.tool.execute("character count of hello")
        assert result.success
        assert result.output == 5

    def test_empty_input(self):
        result = self.tool.execute("")
        assert not result.success
        assert result.error is not None

    def test_operation_only_no_text(self):
        result = self.tool.execute("uppercase")
        assert not result.success

    def test_can_handle_positive(self):
        score = self.tool.can_handle("convert to uppercase")
        assert score > 0

    def test_can_handle_negative(self):
        score = self.tool.can_handle("what is the weather in Paris")
        assert score == 0

    def test_default_to_uppercase_when_no_operation(self):
        result = self.tool.execute("some random text")
        assert result.success
        assert result.output == "SOME RANDOM TEXT"

    def test_metadata_includes_operation(self):
        result = self.tool.execute("reverse hello")
        assert result.metadata["operation"] == "reverse"
        assert result.metadata["original_text"] == "hello"


# --- CalculatorTool ---


class TestCalculatorTool:
    def setup_method(self):
        self.tool = CalculatorTool()

    def test_addition(self):
        result = self.tool.execute("calculate 3 + 5")
        assert result.success
        assert result.output == 8

    def test_complex_expression(self):
        result = self.tool.execute("15 * 3 + 7")
        assert result.success
        assert result.output == 52

    def test_division(self):
        result = self.tool.execute("calculate 10 / 4")
        assert result.success
        assert result.output == 2.5

    def test_division_by_zero(self):
        result = self.tool.execute("10 / 0")
        assert not result.success
        assert "zero" in result.error.lower()

    def test_power(self):
        result = self.tool.execute("2 ** 8")
        assert result.success
        assert result.output == 256

    def test_no_expression(self):
        result = self.tool.execute("hello world")
        assert not result.success
        assert result.error is not None

    def test_parentheses(self):
        result = self.tool.execute("(3 + 5) * 2")
        assert result.success
        assert result.output == 16

    def test_float_result(self):
        result = self.tool.execute("7 / 2")
        assert result.success
        assert result.output == 3.5

    def test_malicious_input_rejected(self):
        result = self.tool.execute("__import__('os').system('echo hacked')")
        assert not result.success

    def test_can_handle_positive(self):
        score = self.tool.can_handle("calculate 3 + 5")
        assert score > 0

    def test_can_handle_negative(self):
        score = self.tool.can_handle("convert text to uppercase")
        assert score == 0

    def test_metadata_includes_expression(self):
        result = self.tool.execute("calculate 2 + 3")
        assert result.success
        assert result.metadata["expression"] == "2 + 3"

    def test_gibberish_with_numbers_rejected(self):
        """'e1.5 + abc' should not extract '1.5' as a valid expression."""
        result = self.tool.execute("e1.5 + abc")
        assert not result.success

    def test_bare_number_rejected(self):
        """A single number with no operator is not a calculation."""
        result = self.tool.execute("calculate 42")
        assert not result.success


# --- WeatherMockTool ---


class TestWeatherMockTool:
    def setup_method(self):
        self.tool = WeatherMockTool()

    def test_basic_weather(self):
        result = self.tool.execute("weather in Toronto")
        assert result.success
        assert "Toronto" in result.output
        assert "°C" in result.output

    def test_deterministic_output(self):
        r1 = self.tool.execute("weather in London")
        r2 = self.tool.execute("weather in London")
        assert r1.output == r2.output

    def test_different_cities(self):
        r1 = self.tool.execute("weather in Tokyo")
        r2 = self.tool.execute("weather in Sydney")
        assert r1.metadata["temperature_c"] != r2.metadata["temperature_c"] or \
               r1.metadata["condition"] != r2.metadata["condition"]

    def test_no_city_provided(self):
        result = self.tool.execute("weather")
        assert isinstance(result.success, bool)

    def test_question_format(self):
        result = self.tool.execute("What's the weather in Montreal?")
        assert result.success
        assert "Montreal" in result.output

    def test_metadata_includes_city(self):
        result = self.tool.execute("weather in Vancouver")
        assert result.success
        assert result.metadata["city"] == "Vancouver"
        assert "temperature_c" in result.metadata

    def test_can_handle_positive(self):
        score = self.tool.can_handle("what's the weather in Paris")
        assert score > 0

    def test_can_handle_negative(self):
        score = self.tool.can_handle("calculate 3 + 5")
        assert score == 0


# --- UnitConverterTool ---


class TestUnitConverterTool:
    def setup_method(self):
        self.tool = UnitConverterTool()

    # Length

    def test_km_to_miles(self):
        result = self.tool.execute("convert 100 km to miles")
        assert result.success
        assert "62.137" in result.output
        assert result.metadata["category"] == "length"

    def test_feet_to_meters(self):
        result = self.tool.execute("10 feet to meters")
        assert result.success
        assert "3.048" in result.output

    def test_inches_to_cm(self):
        result = self.tool.execute("12 inches to cm")
        assert result.success
        assert "30.48" in result.output

    # Weight

    def test_kg_to_pounds(self):
        result = self.tool.execute("75 kg to pounds")
        assert result.success
        assert "165.3" in result.output
        assert result.metadata["category"] == "weight"

    def test_ounces_to_grams(self):
        result = self.tool.execute("8 ounces to grams")
        assert result.success
        assert "226.796" in result.output

    # Temperature

    def test_celsius_to_fahrenheit(self):
        result = self.tool.execute("100 celsius to fahrenheit")
        assert result.success
        assert "212" in result.output
        assert result.metadata["category"] == "temperature"

    def test_fahrenheit_to_celsius(self):
        result = self.tool.execute("32 fahrenheit to celsius")
        assert result.success
        assert "0" in result.output

    def test_celsius_to_kelvin(self):
        result = self.tool.execute("0 celsius to kelvin")
        assert result.success
        assert "273.15" in result.output

    # Data size

    def test_gb_to_mb(self):
        result = self.tool.execute("2 gb to mb")
        assert result.success
        assert "2048" in result.output
        assert result.metadata["category"] == "data"

    def test_tb_to_gb(self):
        result = self.tool.execute("1 tb to gb")
        assert result.success
        assert "1024" in result.output

    # Error handling

    def test_cross_category_rejected(self):
        result = self.tool.execute("10 km to kg")
        assert not result.success
        assert "Cannot convert" in result.error

    def test_unknown_unit(self):
        result = self.tool.execute("10 foobar to miles")
        assert not result.success
        assert "Unknown unit" in result.error

    def test_empty_input(self):
        result = self.tool.execute("")
        assert not result.success

    def test_no_conversion_pattern(self):
        result = self.tool.execute("just some random text")
        assert not result.success

    def test_can_handle_positive(self):
        score = self.tool.can_handle("convert 100 km to miles")
        assert score > 0

    def test_can_handle_negative(self):
        score = self.tool.can_handle("what is the weather in paris")
        assert score == 0

    def test_negative_value(self):
        result = self.tool.execute("-40 celsius to fahrenheit")
        assert result.success
        assert "-40" in result.output

    def test_decimal_value(self):
        result = self.tool.execute("2.5 km to meters")
        assert result.success
        assert "2500" in result.output

    def test_change_prefix(self):
        """'change 4.6 yard to km' should work like 'convert 4.6 yard to km'."""
        result = self.tool.execute("change 4.6 yard to km")
        assert result.success
        assert "4.6" in result.output
        assert result.metadata["category"] == "length"
