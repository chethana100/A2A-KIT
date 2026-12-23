"""Walks through the demo: discovery, direct call, streaming, multi-turn, delegation, auth failure."""
import asyncio
import os

from a2a_kit.client import RemoteAgent, RemoteAgentError

KEY = os.environ.get("CALC_API_KEY", "demo-secret-123")
CALC, PLAN = "http://127.0.0.1:9001", "http://127.0.0.1:9002"


def h(t): print(f"\n=== {t} ===")


async def main():
    h("1. Discovery: read both Agent Cards")
    for url in (CALC, PLAN):
        async with RemoteAgent(url, api_key=KEY) as a:
            print(f"{a.card.name}: skills={[s.id for s in a.card.skills]}  streaming={a.card.capabilities.streaming}")

    async with RemoteAgent(CALC, api_key=KEY) as calc:
        h("2. Direct call to Agent B")
        print((await calc.ask("12*7 + 3")).text)

        h("3. Streaming: watch task states live")
        async for ev in calc.stream("convert 10 km to mi"):
            print(f"  [{ev.kind}/{ev.state}] {ev.text}")

        h("4. Multi-turn: agent asks a question, same context continues")
        r1 = await calc.ask("convert 5 km")
        print(f"  state={r1.state}: {r1.text}")
        r2 = await calc.ask("mi", context_id=r1.context_id, task_id=r1.task_id)
        print(f"  state={r2.state}: {r2.text}")

    h("5. Delegation: Agent A (planner) calls Agent B (calculator) by itself")
    async with RemoteAgent(PLAN, api_key=KEY) as planner:
        async for ev in planner.stream("Plan a 120 km trip"):
            print(f"  [{ev.kind}/{ev.state}] {ev.text}")

    h("6. Security: wrong API key is rejected")
    try:
        async with RemoteAgent(CALC, api_key="wrong") as bad:
            print((await bad.ask("1+1")).text)
    except RemoteAgentError as e:
        print("  rejected as expected:", str(e)[:110])


asyncio.run(main())
