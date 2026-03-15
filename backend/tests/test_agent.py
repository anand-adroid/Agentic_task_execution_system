"""Tests for the AgentController - tool selection and multi-step logic."""

import pytest

from backend.agent.controller import AgentController
from backend.tools.registry import ToolRegistry
from backend.tools.text_processor import TextProcessorTool
from backend.tools.calculator import CalculatorTool
from backend.tools.weather_mock import WeatherMockTool
from backend.tools.unit_converter import UnitConverterTool


@pytest.fixture
def agent() -> AgentController:
    registry = ToolRegistry()
    registry.register(TextProcessorTool())
    registry.register(CalculatorTool())
    registry.register(WeatherMockTool())
    registry.register(UnitConverterTool())
    return AgentController(registry)


class TestAgentController:
    def test_selects_text_tool(self, agent):
        resp = agent.process_task("Convert hello to uppercase")
        assert resp.success
        assert "TextProcessorTool" in resp.tools_used
        assert resp.final_output == "HELLO"

    def test_selects_calculator_tool(self, agent):
        resp = agent.process_task("Calculate 10 + 20")
        assert resp.success
        assert "CalculatorTool" in resp.tools_used
        assert resp.final_output == 30

    def test_selects_weather_tool(self, agent):
        resp = agent.process_task("What's the weather in Montreal?")
        assert resp.success
        assert "WeatherMockTool" in resp.tools_used
        assert "Montreal" in resp.final_output

    def test_multi_step_execution(self, agent):
        resp = agent.process_task("calculate 3 + 5 then convert to uppercase")
        assert resp.success
        assert len(resp.tools_used) == 2
        assert "CalculatorTool" in resp.tools_used
        assert "TextProcessorTool" in resp.tools_used

    def test_no_matching_tool(self, agent):
        resp = agent.process_task("translate this to French")
        assert not resp.success
        assert resp.error is not None

    def test_execution_trace_structure(self, agent):
        resp = agent.process_task("Convert hello to uppercase")
        assert len(resp.steps) >= 3  # received, selected, result, returning
        step_actions = [s.action for s in resp.steps]
        assert "Received input" in step_actions
        assert "Selected tool" in step_actions
        assert "Returning result" in step_actions

    def test_response_serialization(self, agent):
        resp = agent.process_task("Calculate 2 + 2")
        d = resp.to_dict()
        assert isinstance(d, dict)
        assert "task" in d
        assert "final_output" in d
        assert "steps" in d
        assert isinstance(d["steps"], list)

    def test_independent_and_connector(self, agent):
        """'and' should split into independent tasks (no output chaining)."""
        resp = agent.process_task(
            "calculate 5 + 10 and convert hello to uppercase"
        )
        assert resp.success
        assert len(resp.tools_used) == 2
        assert "CalculatorTool" in resp.tools_used
        assert "TextProcessorTool" in resp.tools_used
        # Both results should appear in the combined output
        assert "15" in str(resp.final_output)
        assert "HELLO" in str(resp.final_output)
        # No "Chaining output" step should appear
        step_actions = [s.action for s in resp.steps]
        assert "Chaining output" not in step_actions

    def test_chain_then_connector(self, agent):
        """'then' should chain the output from the previous sub-task."""
        resp = agent.process_task(
            "calculate 3 + 5 then convert to uppercase"
        )
        assert resp.success
        step_actions = [s.action for s in resp.steps]
        assert "Chaining output" in step_actions

    def test_whitespace_gap_splits_tasks(self, agent):
        """Runs of 3+ spaces should be treated as task separators."""
        resp = agent.process_task(
            "9*129.9875467             change 4.6 yard to km"
            "     convert wowzie to upper case    weather chennai"
        )
        assert resp.success
        assert len(resp.tools_used) == 4
        assert "CalculatorTool" in resp.tools_used
        assert "UnitConverterTool" in resp.tools_used
        assert "TextProcessorTool" in resp.tools_used
        assert "WeatherMockTool" in resp.tools_used

    def test_selects_unit_converter(self, agent):
        """UnitConverterTool should handle conversion requests."""
        resp = agent.process_task("change 4.6 yard to km")
        assert resp.success
        assert "UnitConverterTool" in resp.tools_used
        assert "4.6" in str(resp.final_output)
