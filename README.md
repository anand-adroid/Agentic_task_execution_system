# BMO Agent Tool

A lightweight agentic task execution system built with FastAPI and Streamlit. You type a task in natural language, the agent figures out which tool(s) to use, runs them, and gives you back a full execution trace so you can see exactly what happened under the hood.

## Architecture

```
  Streamlit UI  <--- HTTP/REST --->  FastAPI Backend
  (frontend/)                        (backend/app.py)
                                          |
                                    AgentController
                                     (agent/)
                                          |
                     +----------+---------+---------+----------+
                     |          |         |         |          |
                  Text       Calc     Weather    Unit       (future
                 Processor   ulator    Mock     Converter    tools)
                                          |
                                       SQLite
                                    (persistence/)
```

The frontend and backend are completely separate -- Streamlit talks to FastAPI over REST, so you could swap in a React frontend without touching the backend.

All tools inherit from `BaseTool` and get registered in a `ToolRegistry`. To add a new tool you just create one file and register it -- nothing else needs to change. The `AgentController` sits in the middle: it parses the user's intent, picks the best tool via confidence scoring, handles multi-step chaining, and builds the execution trace.

The calculator uses AST-based expression parsing instead of `eval()` to avoid code injection.

## Quick Start

**Prerequisites:** Python 3.10+

```bash
python3 -m venv venv
source venv/bin/activate        # Linux/Mac
# venv\Scripts\activate         # Windows

pip install -r requirements.txt
```

### Run both services

```bash
python run.py
```

This starts the backend at http://localhost:8000 (Swagger docs at /docs) and the frontend at http://localhost:8501.

### Run separately

```bash
# Backend only
uvicorn backend.app:app --reload --port 8000

# Frontend only (needs the backend running)
streamlit run frontend/app.py
```

### Docker

```bash
docker-compose up --build
```

### Tests

```bash
pytest backend/tests/ -v
```

Tests covering tools, agent logic, and API endpoints.

## API Endpoints

| Method | Endpoint           | Description                        |
|--------|--------------------|------------------------------------|
| POST   | `/api/tasks`       | Submit a task for agent processing |
| GET    | `/api/tasks`       | List task history                  |
| GET    | `/api/tasks/{id}`  | Get task with full execution trace |
| DELETE | `/api/tasks/{id}`  | Delete a task                      |
| GET    | `/api/tools`       | List available tools               |
| GET    | `/api/health`      | Health check                       |

## Tools

| Tool              | What it does                                                   |
|-------------------|----------------------------------------------------------------|
| TextProcessorTool | uppercase, lowercase, title case, word/char/sentence count, reverse |
| CalculatorTool    | Safe arithmetic: +, -, *, /, //, %, ** (with exponent limits)  |
| WeatherMockTool   | Deterministic mock weather for any city (hash-based)           |
| UnitConverterTool | Length, weight, temperature, and data size conversions          |

### Adding a new tool

1. Create `backend/tools/my_tool.py`, subclass `BaseTool`
2. Set `name`, `description`, `keywords`, implement `execute()`
3. Register it in `backend/app.py` during startup

That's it -- no changes to the controller, registry, or existing tools.

## Multi-step Tasks

The agent handles compound tasks by splitting on connectors:

- **Chaining** ("then", "and then", "after that") -- output from one tool feeds into the next
- **Independent** ("and", "also") -- each sub-task runs on its own

Newlines in input are treated as "and" (independent). So you can paste multiple tasks on separate lines and they'll all run.

## Error Handling

Every tool returns a `ToolResult` (success + output, or error message) instead of raising exceptions. The controller wraps everything in a catch-all so it never crashes regardless of input. The calculator caps exponents at 1000 to prevent hangs on huge numbers, and long output strings get truncated in the trace. The API layer has its own try/except with proper HTTP status codes.

## Assumptions & Tradeoffs

**Rule-based intent matching over NLP** -- Keyword + confidence scoring is transparent and easy to test. In a real system I'd swap this for an LLM-based classifier.

**SQLite for persistence** -- No setup needed, works fine for a single-instance demo. Would use PostgreSQL in production.

**Streamlit for the frontend** -- Fast to build, keeps the whole stack in Python. It hits the REST API, so a React frontend could replace it without backend changes.

**Deterministic mock weather** -- Same city always gives the same data, which makes tests reliable.

## What I'd Improve With More Time

- LLM-based intent classification (e.g., function-calling) instead of keyword matching
- React frontend for better interactivity


## Time Spent

~8 hours
