# A2A-KIT – Agent-to-Agent Communication Framework

## 1. About this project

**A2A-KIT is a demonstration project** that shows how AI agents built using different frameworks can communicate and work together using Google's Agent-to-Agent (A2A) protocol.

The main idea is simple:

Instead of building communication separately for every AI agent, A2A-KIT provides a reusable communication layer that connects them.

This repository demonstrates:
- Communication between independent agents.
- Agent discovery using Agent Cards.
- Python-based agents.
- LangChain agents.
- LangGraph agents.
- Google Gemini-powered agents.
- Multi-agent orchestration.
- A Streamlit dashboard to interact with the agents.

**Note:** This repository contains the framework along with demonstration agents. It is intended for learning, testing, and demonstrating A2A communication.

## 2. Project architecture

The project has three main parts:

1. **A2A-KIT Core:** Handles communication between agents using the A2A protocol.
2. **Demonstration Agents:** Shows how agents built with different frameworks can connect.
3. **Streamlit Dashboard:** Provides a user interface to interact with the agents.

## 3. Technologies used

- Python
- Google A2A Protocol
- A2A SDK
- LangChain
- LangGraph
- Google Gemini API
- Streamlit
- YAML

## 4. Project structure

```text
A2A-KIT/
│
├── src/a2a_kit/       # Reusable A2A communication module
├── examples/          # Demonstration agents
├── tests/             # Framework tests
├── docs/              # Documentation
├── scripts/           # Helper scripts
├── dashboard.py       # Streamlit dashboard
├── pyproject.toml     # Project dependencies
├── .env.example       # Example environment configuration
└── README.md
```

## 5. Requirements

Before running the project, install:

- Python 3.10 or later (check project compatibility).
- Git.
- A Google Gemini API key for Gemini-powered demonstrations.

## 6. Download the project

Open PowerShell or a terminal and run:

```powershell
git clone https://github.com/chethana100/A2A-KIT.git
cd A2A-KIT
```

## 7. Create a virtual environment

Create an isolated Python environment:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.venv\Scripts\Activate.ps1
```

## 8. Install dependencies

Install the project and development dependencies:

```powershell
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Install Streamlit if it is not already included:

```powershell
pip install streamlit
```

## 9. Configure the Gemini API key

Gemini-powered agents require a Google Gemini API key.

1. Create a copy of `.env.example` and name it `.env`.
2. Open `.env`.
3. Add your Gemini API key using the environment variable name specified in `.env.example`.
4. Save the file.

**Important:** Never upload your `.env` file or share your API key publicly.

Agents that do not use Gemini can be tested without a Gemini API key.

## 10. Run the demonstration agents

Each agent runs as an independent service and communicates through the A2A protocol.

The repository includes demonstrations such as:

| Agent | Purpose |
|---|---|
| Calculator Agent | Demonstrates a basic Python agent |
| Trip Planner Agent | Demonstrates LangChain integration |
| Gemini Research Agent | Demonstrates Gemini API integration |
| Gemini LangChain Agent | Demonstrates Gemini with LangChain |
| Gemini LangGraph Agent | Demonstrates Gemini with LangGraph |
| Multi-Agent Orchestrator | Demonstrates communication between multiple agents |

To start an agent, open a separate PowerShell terminal, activate the virtual environment, and run:

```powershell
python -m a2a_kit.cli serve --config <path-to-agent.yaml>
```

Replace `<path-to-agent.yaml>` with the configuration file of the agent you want to run.

Start the required agents in separate terminals before using the dashboard.

## 11. Run the Streamlit dashboard

Once the required agents are running, open another terminal.

Activate the virtual environment:

```powershell
.venv\Scripts\Activate.ps1
```

Launch the dashboard:

```powershell
python -m streamlit run dashboard.py
```

Streamlit will provide a local URL. Open that URL in your browser to access the dashboard.

The dashboard demonstrates interaction with the running agents.

## 12. Run tests

To check the framework:

```powershell
pytest
```

## 13. Build your own agent

A2A-KIT is designed to make agent integration easier.

Developers can:

1. Write their own agent logic.
2. Create an `agent.yaml` configuration file.
3. Connect the agent through A2A-KIT.
4. Start the agent using the A2A-KIT server.
5. Communicate with it using the `RemoteAgent` client.

For a detailed guide, see:

`docs/ADD_YOUR_AGENT.md`

## 14. Important note

This repository is a working demonstration and learning project. It showcases how agents using different frameworks can communicate through a common A2A layer.

The reusable core and the demonstration applications are included together in this repository.

---

**Author:** Chethana S Nair

**Repository:** https://github.com/chethana100/A2A-KIT
