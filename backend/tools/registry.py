"""Registry that holds all registered tools and provides lookup by name or input."""

from .base import BaseTool


class ToolRegistry:
    """Name -> tool mapping with lookup helpers."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance. Raises if the name is already taken."""
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        """Look up a tool by its exact name."""
        return self._tools.get(name)

    def match(self, task_input: str) -> list[tuple[BaseTool, float]]:
        """Return tools with confidence > 0, sorted best-match first."""
        scored = [
            (tool, tool.can_handle(task_input))
            for tool in self._tools.values()
        ]
        return sorted(
            [(t, s) for t, s in scored if s > 0],
            key=lambda x: x[1],
            reverse=True,
        )

    def list_tools(self) -> list[dict[str, str]]:
        """Return name + description for each registered tool."""
        return [
            {"name": t.name, "description": t.description}
            for t in self._tools.values()
        ]

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools
