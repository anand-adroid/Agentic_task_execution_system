"""FastAPI app exposing the agent as a REST API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.agent.controller import AgentController
from backend.models.schemas import TaskRequest, TaskResponse, TaskHistoryItem
from backend.persistence.database import TaskDatabase
from backend.tools import (
    ToolRegistry,
    TextProcessorTool,
    CalculatorTool,
    WeatherMockTool,
    UnitConverterTool,
)

logger = logging.getLogger(__name__)

# App state (populated during startup)

registry = ToolRegistry()
db = TaskDatabase()
agent: AgentController | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Register tools and wire up the agent."""
    global agent
    # Guard against double-registration (e.g., during testing)
    if "TextProcessorTool" not in registry:
        registry.register(TextProcessorTool())
    if "CalculatorTool" not in registry:
        registry.register(CalculatorTool())
    if "WeatherMockTool" not in registry:
        registry.register(WeatherMockTool())
    if "UnitConverterTool" not in registry:
        registry.register(UnitConverterTool())
    agent = AgentController(registry)
    logger.info("Agent initialized with %d tools", len(registry))
    yield


app = FastAPI(
    title="BMO Agent Tool API",
    description="Lightweight agentic tool execution system",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS so the Streamlit frontend can call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Endpoints


@app.post("/api/tasks", response_model=TaskResponse, status_code=201)
async def create_task(request: TaskRequest):
    """Accept a user task, process it through the agent, persist & return."""
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized yet")
    try:
        result = agent.process_task(request.task)
        result_dict = result.to_dict()
        task_id = db.save_task(result_dict)
        result_dict["id"] = task_id
        return result_dict
    except Exception as e:
        logger.exception("Unhandled error processing task: %s", request.task)
        raise HTTPException(
            status_code=500,
            detail=f"Internal error while processing task: {e}",
        )


@app.get("/api/tasks", response_model=list[TaskHistoryItem])
async def list_tasks(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """Return task history, newest first."""
    return db.get_history(limit=limit, offset=offset)


@app.get("/api/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: int):
    """Retrieve a single task with its full execution trace."""
    task = db.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: int):
    """Delete a task from history."""
    if not db.delete_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found")
    return {"detail": "Task deleted"}


@app.get("/api/tools")
async def list_tools():
    """List all registered tools and their descriptions."""
    return registry.list_tools()


@app.get("/api/health")
async def health_check():
    """Simple health/readiness probe."""
    return {
        "status": "healthy",
        "tools_registered": len(registry),
        "agent_ready": agent is not None,
    }
