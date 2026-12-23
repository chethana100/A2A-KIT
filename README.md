# a2a-kit

A reusable Agent-to-Agent module for **A2A protocol v1.0**, built on the official `a2a-sdk` (1.4.x).
Build the communication layer once; give each agent only a YAML file and its own task-processing logic.

## Quick start
```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"        # add ,langgraph for the LangGraph adapter
pytest                         # 19 tests
./scripts/run_demo.sh          # two independent agents talking over A2A
```

## Add your own agent (3 steps)
1. **Write the logic** (no A2A knowledge needed):
   ```python
   from a2a_kit import Final, Progress
   async def handle(task):                 # task.text, task.history, task.context_id
       yield Progress("thinking...")
       yield Final(text=f"You said: {task.text}")
   ```
2. **Write `agent.yaml`** (name, skills, port, `logic.use: my_pkg.module:handle`, optional `auth`, `peers`).
3. **Run:** `a2a-kit serve --config agent.yaml`

What your logic can yield: `Progress(text)`, `NeedInput(question)`, `Final(text=, data=)`, `Failed(text)`.
Returning a plain string also works.

## Calling other agents
```python
from a2a_kit.client import RemoteAgent
async with RemoteAgent("http://host:9001", api_key="...") as agent:
    reply = await agent.ask("convert 10 km to mi")      # reply.text / reply.data / reply.state
    async for ev in agent.stream("..."): print(ev.state, ev.text)
    tool = agent.as_tool()   # plain async fn -> wrap as a LangGraph/LangChain/ADK tool
```

## Also included
- **Peers:** declare `peers:` in YAML, then `config.peer("name")` returns an authenticated `RemoteAgent`.
- **Persistence:** `task_store: sqlite` (+ `sqlite_path`) keeps tasks across restarts (`pip install -e ".[sqlite]"`).
- **Task control:** `agent.get_task(id)` and `agent.cancel(id)`.
- **Auth:** `auth.type: api_key`; the secret is read from an env var, never from YAML. The Agent Card stays public.
- Step-by-step guide: `docs/ADD_YOUR_AGENT.md`.

## Framework adapters
| Agent built with | How to plug in |
|---|---|
| Plain Python | `logic.use` -> async function, async generator, or class with `.handle()` |
| LangGraph | `LangGraphLogic(compiled_graph, input_key=, output_key=)` (done, tested) |
| LangChain | `LangChainLogic(runnable, input_key=, output_key=)` (done, tested; tool calls stream as progress) |
| Google ADK / CrewAI | not needed for this project; add one small file in `adapters/` if that changes |

## Layout
`src/a2a_kit/` the module | `examples/` two demo agents (+ LangGraph variant) | `tests/` | `scripts/` demo
