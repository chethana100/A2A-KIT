# Add your own agent in 5 minutes

You never touch A2A. You write your agent's logic, a YAML file, and run one command.

## 1. Pick how to plug in your logic
| Your agent is | In `agent.yaml` set `logic.use` to | Notes |
|---|---|---|
| Plain Python | `my_pkg.mod:handle` (async function / async generator / class with `.handle`) | simplest |
| LangGraph | `my_pkg.graph:logic` where `logic = LangGraphLogic(compiled_graph, input_key="q", output_key="answer")` | each graph node streams as progress |
| LangChain | `my_pkg.chain:logic` where `logic = LangChainLogic(runnable, input_key="question")` | tool calls stream as progress |

Your logic receives `task.text` (latest message), `task.history` (earlier turns) and `task.context_id`.
It answers with `Progress(...)`, `NeedInput("question?")`, `Final(text=, data=)` or `Failed("why")`.
Returning a plain string is the same as `Final(text=...)`.

## 2. Write `agent.yaml`
```yaml
agent: {name: My Agent, description: What it does}
server: {host: 127.0.0.1, port: 9010}     # public_url: https://... when deployed
skills:
  - {id: my-skill, name: My skill, description: What it can do, tags: [x]}
logic: {use: my_pkg.mod:handle}
auth: {type: api_key, key_env: MY_AGENT_KEY}   # optional; export MY_AGENT_KEY=...
task_store: sqlite                              # optional; default is memory
peers:                                          # optional: agents this one calls
  calculator: {url: http://127.0.0.1:9001, key_env: CALC_API_KEY}
```

## 3. Run and check
```bash
a2a-kit serve --config agent.yaml
a2a-kit card http://127.0.0.1:9010              # see the Agent Card
a2a-kit ask  http://127.0.0.1:9010 "hello" --key $MY_AGENT_KEY
```

## 4. Call another agent from your logic
```python
from a2a_kit import AgentConfig
cfg = AgentConfig.from_yaml("agent.yaml")
async with cfg.peer("calculator") as calc:
    reply = await calc.ask("convert 10 km to mi")   # reply.text, reply.data, reply.state
```
As a LangChain tool: `StructuredTool.from_function(coroutine=calc.as_tool(), name=..., description=...)`.

## Troubleshooting
- `auth.type=api_key but env var ... is not set`: export the key before starting.
- `Cannot reach agent at ...`: wrong URL/port or the agent isn't running.
- Skills need at least one tag; `a2a-kit` fills in `general` if you omit it.
- Behind a proxy or in Docker, set `server.public_url` to the address OTHER agents will use.
