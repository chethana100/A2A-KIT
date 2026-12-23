# A2A-KIT — Multi-Agent Communication Framework

A reusable Python framework for building and connecting AI agents using the **Agent2Agent (A2A) Protocol**.

A2A-KIT provides a common communication layer that allows agents built with different frameworks and technologies to discover each other, exchange messages, delegate tasks, and collaborate — without requiring every agent to use the same framework.

This repository includes the reusable A2A communication module, six example agents, and an interactive dashboard demonstrating agent-to-agent communication.

## What does this project do?

Imagine having multiple AI agents, each with a different responsibility:

- One agent performs research.
- Another analyzes information.
- Another handles calculations.
- A coordinator delegates tasks to other agents and combines their responses.

Instead of building these agents into one application, A2A-KIT allows them to run independently and communicate through the A2A protocol.

## Architecture

```text
                  User
                   |
             Streamlit Dashboard
                   |
          Multi-Agent Orchestrator
                   |
          A2A Agent Communication
                   |
       +-----------+-----------+
       |           |           |
   Research    LangChain    LangGraph
    Agent       Agent        Agent
       |
   Google Gemini

   Additional Agents:
   Calculator Agent <----> Trip Planner Agent
```

Each agent runs as an independent service and exposes an A2A-compatible Agent Card.

## Six Demonstration Agents

| Agent | Technology | Port | Responsibility |
|---|---|---:|---|
| Calculator Agent | Custom Python | 9001 | Performs calculations |
| Trip Planner Agent | Custom Python + A2A | 9002 | Plans trips using the Calculator Agent |
| Gemini Research Agent | Google GenAI SDK | 9003 | Generates research responses |
| Gemini LangChain Agent | LangChain + Gemini | 9004 | Processes requests using LangChain |
| Gemini LangGraph Agent | LangGraph + Gemini | 9006 | Executes graph-based agent workflows |
| Multi-Agent Orchestrator | LangGraph + A2A | 9007 | Coordinates multiple agents and combines results |

## Key Features

- **Framework-independent communication:** Connect agents built using different technologies.
- **Agent discovery:** Retrieve Agent Cards to understand an agent's identity and capabilities.
- **Direct communication:** Send tasks to remote agents.
- **Streaming:** Receive progress updates while an agent is processing a task.
- **Task delegation:** Allow one agent to call another agent to complete part of its work.
- **Multi-agent orchestration:** Coordinate multiple agents and combine their responses.
- **Authentication:** Protect agent endpoints using API-key authentication.
- **Task management:** Retrieve and cancel tasks.
- **Persistence:** Optional SQLite-based task storage.
- **Interactive dashboard:** Explore agents and test their communication.

## Technology Stack

- Python
- A2A Protocol
- Official A2A Python SDK
- Google Gemini API
- LangChain
- LangGraph
- Streamlit
- FastAPI / Uvicorn
- SQLite
- Pytest

## Project Structure

```text
a2a-kit/
│
├── src/
│   └── a2a_kit/
│       ├── client/
│       ├── server/
│       ├── adapters/
│       ├── config.py
│       ├── security.py
│       └── cli.py
│
├── examples/
│   ├── agent_calculator/
│   ├── agent_planner/
│   ├── agent_research/
│   ├── agent_langchain/
│   ├── agent_langgraph/
│   └── agent_orchestrator/
│
├── tests/
├── docs/
├── scripts/
├── dashboard.py
├── pyproject.toml
└── README.md
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/chethana100/A2A-KIT.git
cd A2A-KIT
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install the core module

```bash
python -m pip install -e .
```

### 4. Install demonstration dependencies

```bash
python -m pip install pytest pytest-asyncio google-genai langchain-core langchain-google-genai langgraph streamlit
```

### 5. Configure environment variables

Set your Gemini API key:

```powershell
$env:GOOGLE_API_KEY="your-gemini-api-key"
```

For the Calculator and Trip Planner agents:

```powershell
$env:CALC_API_KEY="demo-secret-123"
```

Use your own secure key for non-demo deployments. Never commit API keys or secrets to GitHub.

### 6. Start the agents

Run each command in a separate terminal from the project root.

```powershell
python -m a2a_kit.cli serve --config examples/agent_calculator/agent.yaml
```

```powershell
python -m a2a_kit.cli serve --config examples/agent_planner/agent.yaml
```

```powershell
python -m a2a_kit.cli serve --config examples/agent_research/agent.yaml
```

```powershell
python -m a2a_kit.cli serve --config examples/agent_langchain/agent.yaml
```

```powershell
python -m a2a_kit.cli serve --config examples/agent_langgraph/agent.yaml
```

```powershell
python -m a2a_kit.cli serve --config examples/agent_orchestrator/agent.yaml
```

Start the Calculator, Planner, Research, LangChain, and LangGraph agents before starting the Orchestrator.

### 7. Launch the dashboard

```powershell
python -m streamlit run dashboard.py
```

The dashboard provides:

- Agent status and discovery
- Direct agent communication
- Streaming responses
- Multi-agent collaboration
- Task delegation demonstrations
- Authentication testing

## Using A2A-KIT in Your Own Project

The core module is designed to be reusable.

To connect a new agent:

1. Implement its task-processing logic.
2. Define its identity, skills, and endpoint in an `agent.yaml` file.
3. Start it using the A2A-KIT server.

Example:

```python
from a2a_kit import Final, Progress

async def handle(task):
    yield Progress("Processing your request...")

    yield Final(
        text=f"Agent received: {task.text}"
    )
```

You can also connect to a remote agent:

```python
from a2a_kit.client import RemoteAgent

async with RemoteAgent("http://localhost:9001") as agent:
    response = await agent.ask("Calculate 25 * 4")

    print(response.text)
```

## Testing

Run the test suite:

```bash
pytest
```

## Project Goals

A2A-KIT explores how independently developed AI agents can work together through a standardized communication protocol.

The goal is to separate **agent intelligence from agent communication**, making it easier to integrate different frameworks and build modular multi-agent systems.

## Author

**Chethana S Nair**

GitHub: [@chethana100](https://github.com/chethana100)

---

*Built as a practical exploration of Agent-to-Agent communication, AI agents, and multi-agent orchestration.*
