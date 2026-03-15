"""AgentController - handles task parsing, tool selection, and execution."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from backend.tools.base import BaseTool, ToolResult
from backend.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


@dataclass
class ExecutionStep:
    """Single step in the execution trace."""

    step_number: int
    action: str
    detail: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step_number,
            "action": self.action,
            "detail": self.detail,
            "timestamp": self.timestamp,
        }


@dataclass
class AgentResponse:
    """Full response returned after processing, including trace."""

    task: str
    final_output: Any
    success: bool
    tools_used: list[str]
    steps: list[ExecutionStep]
    error: str | None = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "final_output": self.final_output,
            "success": self.success,
            "tools_used": self.tools_used,
            "steps": [s.to_dict() for s in self.steps],
            "error": self.error,
            "timestamp": self.timestamp,
        }


# Multi-step splitting patterns
# Chain connectors (then, and then, after that) pass output forward.
# Independent connectors (and, also) run sub-tasks separately.
# Longer patterns listed first so they match before shorter ones.
_CHAIN_PATTERNS = [
    r"\band then\b",
    r"\b,\s*then\b",
    r"\bafter that\b",
    r"\bthen\b",
]
_INDEPENDENT_PATTERNS = [
    r"\balso\b",
    r"\band\b",
]
_ALL_PATTERNS = _CHAIN_PATTERNS + _INDEPENDENT_PATTERNS
_SPLIT_RE = re.compile(
    "(" + "|".join(_ALL_PATTERNS) + ")", re.IGNORECASE
)
_CHAIN_RE = re.compile(
    "|".join(_CHAIN_PATTERNS), re.IGNORECASE
)


class AgentController:
    """Processes a task through the tool pipeline and returns an AgentResponse."""

    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry


    def process_task(self, task: str) -> AgentResponse:
        """Accept a user task, run it through the pipeline, return result."""
        steps: list[ExecutionStep] = []
        tools_used: list[str] = []
        step_num = 0

        def _step(action: str, detail: str) -> None:
            nonlocal step_num
            step_num += 1
            # Truncate very long detail strings to prevent display issues
            safe_detail = detail if len(detail) <= 500 else detail[:500] + "... (truncated)"
            steps.append(ExecutionStep(step_number=step_num, action=action, detail=safe_detail))
            logger.info("Step %d | %-20s | %s", step_num, action, safe_detail)

        try:
            return self._process_task_inner(task, steps, tools_used, _step)
        except Exception as exc:
            # catch-all so the agent never crashes on unexpected input
            logger.exception("AGENT: Unexpected error processing task")
            _step("Internal error", str(exc)[:200])
            return AgentResponse(
                task=task,
                final_output=None,
                success=False,
                tools_used=tools_used,
                steps=steps,
                error=f"Internal error: {exc}",
            )

    def _process_task_inner(
        self,
        task: str,
        steps: list[ExecutionStep],
        tools_used: list[str],
        _step,
    ) -> AgentResponse:
        """Inner logic, split out so process_task() can wrap it in try/except."""
        logger.info("=" * 60)
        logger.info("AGENT: Processing task: %s", repr(task)[:200])
        logger.info("=" * 60)

        _step("Received input", f'"{task}"')

        # Normalise whitespace: collapse newlines and excess spaces
        normalised = self._normalise_input(task)

        # Detect whether the task can be decomposed into sub-tasks
        sub_tasks, connectors = self._split_task(normalised)
        is_multi = len(sub_tasks) > 1

        if is_multi:
            _step(
                "Multi-step detected",
                f"Decomposed into {len(sub_tasks)} sub-tasks: {sub_tasks}",
            )

        last_output: Any = None
        all_outputs: list[Any] = []  # collect every sub-task result

        for idx, sub_task in enumerate(sub_tasks):
            # Carry forward the previous output only for chaining connectors
            effective_input = sub_task
            should_chain = (
                last_output is not None
                and idx > 0
                and connectors[idx - 1] == "chain"
            )
            if should_chain:
                effective_input = f"{sub_task} {last_output}"
                _step(
                    "Chaining output",
                    f"Passing previous result '{last_output}' into sub-task {idx + 1}",
                )

            # Tool selection
            matches = self.registry.match(effective_input)
            if not matches:
                _step("Tool selection", "No matching tool found")
                logger.warning("AGENT: No tool matched for: %s", sub_task)
                return AgentResponse(
                    task=task,
                    final_output=None,
                    success=False,
                    tools_used=tools_used,
                    steps=steps,
                    error=f"No tool found for sub-task: '{sub_task}'",
                )

            tool, confidence = matches[0]
            _step(
                "Selected tool",
                f"{tool.name} (confidence: {confidence:.2f})",
            )

            # Execute (with retry on transient failures)
            result = self._execute_with_retry(tool, effective_input)

            if result.success:
                _step("Tool result", str(result.output))
                tools_used.append(tool.name)
                last_output = result.output
                all_outputs.append(result.output)
            else:
                _step("Tool error", result.error or "Unknown error")
                logger.error("AGENT: Tool %s failed: %s", tool.name, result.error)
                return AgentResponse(
                    task=task,
                    final_output=None,
                    success=False,
                    tools_used=tools_used,
                    steps=steps,
                    error=result.error,
                )

        # For a single task or chained tasks the last output is the answer.
        # For independent multi-task input, combine all results so the user
        # sees every answer, not just the last one.
        if len(all_outputs) == 1:
            final = all_outputs[0]
        else:
            final = " | ".join(str(o) for o in all_outputs)

        _step("Returning result", "Task completed successfully")
        logger.info("AGENT: Task completed. Output: %s | Tools: %s", final, tools_used)
        logger.info("=" * 60)

        return AgentResponse(
            task=task,
            final_output=final,
            success=True,
            tools_used=tools_used,
            steps=steps,
        )

    @staticmethod
    def _normalise_input(task: str) -> str:
        """Normalise whitespace so the splitter can find task boundaries.

        Rules:
         - Newlines are obvious task separators -> ' and '
         - Runs of 3+ spaces hint that the user typed separate tasks
           with visual gaps between them -> ' and '
         - Remaining double spaces get collapsed to single.
        """
        # Newlines always mean "separate task"
        normalised = re.sub(r"\s*\n+\s*", " and ", task)
        # Large whitespace gaps (3+ spaces) are treated as task boundaries
        normalised = re.sub(r" {3,}", " and ", normalised)
        # Collapse any leftover double spaces
        normalised = re.sub(r"  +", " ", normalised)
        return normalised.strip()

    @staticmethod
    def _split_task(task: str) -> tuple[list[str], list[str]]:
        """Split a compound task into (sub_tasks, connectors).
        connectors[i] is 'chain' or 'independent'."""
        # re.split with capturing group gives [text, conn, text, conn, ...]
        raw_parts = _SPLIT_RE.split(task)

        sub_tasks: list[str] = []
        connectors: list[str] = []

        for i, part in enumerate(raw_parts):
            stripped = part.strip()
            if not stripped:
                continue
            if i % 2 == 0:
                # Even indices are the actual sub-task text
                sub_tasks.append(stripped)
            else:
                # Odd indices are the connector that was matched
                if _CHAIN_RE.fullmatch(stripped):
                    connectors.append("chain")
                else:
                    connectors.append("independent")

        return sub_tasks, connectors

    @staticmethod
    def _execute_with_retry(
        tool: BaseTool, task_input: str, max_retries: int = 2
    ) -> ToolResult:
        """Run the tool, retrying up to max_retries on transient errors."""
        last_result: ToolResult | None = None
        for attempt in range(1, max_retries + 1):
            result = tool.execute(task_input)
            if result.success:
                return result
            last_result = result
            # Only retry if the error seems transient (not a logic error)
            if "Invalid" in (result.error or ""):
                break  # Don't retry invalid input
        return last_result  # type: ignore[return-value]
