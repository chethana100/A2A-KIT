"""Agent A: a trip planner. It does NOT know how to calculate -- it delegates to the
Calculator Agent over A2A using a2a_kit's RemoteAgent."""
import os
import re

from a2a_kit import Failed, Final, Progress, TaskInput
from a2a_kit.client import RemoteAgent, RemoteAgentError


class PlannerAgent:
    def __init__(self, calculator_url: str = "http://127.0.0.1:9001",
                 calculator_key_env: str = "CALC_API_KEY", litres_per_100km: float = 8.0):
        self.calc_url = calculator_url
        self.key_env = calculator_key_env
        self.l100 = litres_per_100km

    async def handle(self, task: TaskInput):
        m = re.search(r"([\d.]+)\s*km", task.text.lower())
        if not m:
            yield Failed("Tell me a trip distance, e.g. 'Plan a 120 km trip'.")
            return
        km = m[1]
        try:
            async with RemoteAgent(self.calc_url, api_key=os.environ.get(self.key_env)) as calc:
                yield Progress(f"Asking {calc.card.name} to convert {km} km to miles...")
                miles = await calc.ask(f"convert {km} km to mi")
                if not miles.ok:
                    yield Failed(f"Calculator said: {miles.text}")
                    return
                yield Progress(f"Asking {calc.card.name} for fuel needed...")
                fuel = await calc.ask(f"{km} * {self.l100} / 100")
                if not fuel.ok:
                    yield Failed(f"Calculator said: {fuel.text}")
                    return
        except RemoteAgentError as exc:
            yield Failed(f"Could not reach the calculator agent: {exc}")
            return
        litres = fuel.data[0]["value"] if fuel.data else "?"
        yield Final(
            text=f"Trip plan: {miles.text}. Fuel needed at {self.l100:g} L/100km: about {litres:.1f} litres.",
            data={"km": float(km), "miles": miles.data[0]["value"], "fuel_litres": litres},
        )
