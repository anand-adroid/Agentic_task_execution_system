from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TaskRequest(BaseModel):
    """Incoming task from the user."""

    task: str = Field(..., min_length=1, max_length=2000, description="The task to process")


class ExecutionStepSchema(BaseModel):
    """One step in the execution trace."""

    step: int
    action: str
    detail: str
    timestamp: str


class TaskResponse(BaseModel):
    """Full response returned after task execution."""

    id: int | None = None
    task: str
    final_output: Any
    success: bool
    tools_used: list[str]
    steps: list[ExecutionStepSchema]
    error: str | None = None
    timestamp: str


class TaskHistoryItem(BaseModel):
    """Summarized view of a past task for the history endpoint."""

    id: int
    task: str
    final_output: Any
    success: bool
    tools_used: list[str]
    timestamp: str
