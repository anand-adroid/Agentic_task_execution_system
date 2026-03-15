"""Base class and result type shared by all tools."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """Returned by every tool after execution."""

    success: bool
    output: Any
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseTool(ABC):
    """All tools inherit from this. Subclasses set name/description/keywords
    and implement execute()."""

    name: str = ""
    description: str = ""
    keywords: list[str] = []

    @abstractmethod
    def execute(self, task_input: str) -> ToolResult:
        """Run the tool on the given input and return a ToolResult."""
        ...

    def can_handle(self, task_input: str) -> float:
        """Return 0.0-1.0 confidence that this tool can handle the input."""
        lower_input = task_input.lower()
        if not self.keywords:
            return 0.0
        matches = sum(1 for kw in self.keywords if kw in lower_input)
        return min(matches / max(len(self.keywords) * 0.3, 1), 1.0)

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name='{self.name}'>"
