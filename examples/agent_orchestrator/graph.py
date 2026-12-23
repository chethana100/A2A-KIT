"""Multi-agent orchestrator (LangGraph + A2A).

It asks several independent agents, one after another, through the A2A protocol.
Each agent's outcome is recorded separately, so one failure never stops the rest and
an error message is never mistaken for an answer. The final report is built in plain
Python from the successful answers (no extra Gemini call).

To add or change an agent, edit DEFAULT_AGENTS (or pass your own list to build_logic).
"""
from __future__ import annotations

import asyncio
import os
import re
import time
from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from a2a_kit.adapters.langgraph import LangGraphLogic
from a2a_kit.client import RemoteAgent, RemoteAgentError


# --------------------------------------------------------------------------
# 1. Which agents to call (data, not code - nothing below is hardcoded to them)
# --------------------------------------------------------------------------
@dataclass
class AgentSpec:
    key: str                      # short id, also the LangGraph node name
    name: str                     # friendly name shown in the report
    url: str                      # where the agent's A2A server listens
    prompt: str                   # template; {question} and {context} are filled in
    timeout: float = 90.0         # seconds to wait for this agent
    api_key_env: str | None = None  # env var holding this agent's API key, if it needs one


DEFAULT_AGENTS = [
    AgentSpec("research", "Gemini Research Agent",
              os.getenv("RESEARCH_AGENT_URL", "http://127.0.0.1:9003"),
              "Research this question and provide important facts:\n{question}"),
    AgentSpec("langchain", "Gemini LangChain Agent",
              os.getenv("LANGCHAIN_AGENT_URL", "http://127.0.0.1:9004"),
              "Analyze this question independently:\n{question}\n{context}"),
    AgentSpec("langgraph", "Gemini LangGraph Agent",
              os.getenv("LANGGRAPH_AGENT_URL", "http://127.0.0.1:9006"),
              "Provide a structured analysis of this question:\n{question}\n{context}"),
]


# --------------------------------------------------------------------------
# 2. Calling one agent safely
# --------------------------------------------------------------------------
def classify_failure(detail: str) -> str:
    """Turn a raw error message into a short, readable category."""
    d = detail.lower()
    if "cannot reach" in d or "connect" in d or "refused" in d:
        return "unreachable"
    if "timed out" in d or "timeout" in d:
        return "timeout"
    if "429" in d or "resource_exhausted" in d or "quota" in d:
        return "quota_exceeded"
    if "503" in d or "unavailable" in d or "overloaded" in d:
        return "model_overloaded"
    if "401" in d or "403" in d or "unauthenticated" in d or "api key" in d:
        return "authentication"
    return "agent_error"


def _clip(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + "..."


async def call_agent(spec: AgentSpec, prompt: str) -> dict[str, Any]:
    """Ask one agent over A2A. NEVER raises: always returns a result dict."""
    started = time.monotonic()
    result: dict[str, Any] = {"key": spec.key, "name": spec.name, "url": spec.url,
                              "status": "failed", "text": "", "error_type": "", "error": "", "seconds": 0.0}

    def failed(error: str, error_type: str | None = None) -> dict[str, Any]:
        result.update(status="failed", error=_clip(error), error_type=error_type or classify_failure(error),
                      seconds=round(time.monotonic() - started, 2))
        return result

    try:
        key = os.environ.get(spec.api_key_env) if spec.api_key_env else None
        async with RemoteAgent(spec.url, api_key=key, timeout=spec.timeout) as agent:
            reply = await asyncio.wait_for(agent.ask(prompt), timeout=spec.timeout)
    except asyncio.TimeoutError:
        return failed(f"No answer within {spec.timeout:g} seconds", "timeout")
    except RemoteAgentError as exc:
        return failed(str(exc))
    except Exception as exc:  # e.g. network/HTTP library errors
        return failed(f"{type(exc).__name__}: {exc}")

    if not reply.ok:  # the agent answered, but its task did not complete
        return failed(reply.text or f"Task ended in state '{reply.state}'")
    if not reply.text.strip():
        return failed("The agent returned an empty answer", "empty_response")
    result.update(status="success", text=reply.text.strip(), seconds=round(time.monotonic() - started, 2))
    return result


# --------------------------------------------------------------------------
# 3. The graph
# --------------------------------------------------------------------------
class OrchestratorState(TypedDict, total=False):
    question: str
    results: dict[str, dict]   # agent key -> result dict
    report: str
    data: dict
    error: str                 # non-empty = the whole task failed
    answer: str


def _context_from(results: dict[str, dict]) -> str:
    """Only SUCCESSFUL answers are passed on to later agents."""
    good = [r for r in results.values() if r["status"] == "success"]
    if not good:
        return ""
    body = "\n\n".join(f"[{r['name']}]\n{r['text']}" for r in good)
    return f"Consider these findings from other agents:\n{body}"


def _fill(template: str, question: str, context: str) -> str:
    """Fill {question} and {context} in ONE pass, so text inside the question
    (even one that looks like a placeholder) is never rewritten."""
    values = {"question": question, "context": context}
    return re.sub(r"\{(question|context)\}", lambda m: values[m.group(1)], template)


def _make_node(spec: AgentSpec):
    async def node(state: OrchestratorState):
        results = dict(state.get("results", {}))
        prompt = _fill(spec.prompt, state["question"], _context_from(results))
        print(f"Contacting {spec.name}...")
        results[spec.key] = await call_agent(spec, prompt)
        r = results[spec.key]
        print(f"  -> {r['status']}" + (f" ({r['error_type']})" if r["status"] == "failed" else ""))
        return {"results": results}
    node.__name__ = spec.key
    return node


REASONS = {
    "unreachable": "agent is not running or not reachable",
    "timeout": "agent took too long to answer",
    "quota_exceeded": "Gemini quota exceeded (try later or use another model)",
    "model_overloaded": "Gemini model temporarily overloaded",
    "authentication": "API key or login rejected",
    "empty_response": "agent returned nothing",
    "agent_error": "agent reported an error",
}


def combine_results(state: OrchestratorState):
    """Build the final report in plain Python. No LLM call."""
    results = list(state.get("results", {}).values())
    ok = [r for r in results if r["status"] == "success"]
    bad = [r for r in results if r["status"] != "success"]
    overall = "complete" if results and not bad else "partial" if ok else "failed"

    lines = ["MULTI-AGENT REPORT", "", f"Question: {state['question']}",
             f"Result: {len(ok)} of {len(results)} agents succeeded ({overall})", "", "AGENT STATUS"]
    for r in results:
        if r["status"] == "success":
            lines.append(f"  [OK]     {r['name']} ({r['seconds']}s)")
        else:
            lines.append(f"  [FAILED] {r['name']} - {REASONS.get(r['error_type'], r['error_type'])}")
    if ok:
        lines += ["", "RESPONSES"]
        for r in ok:
            lines += [f"--- {r['name']} ---", r["text"], ""]
    if bad:
        lines += ["FAILURE DETAILS"]
        lines += [f"  {r['name']}: {r['error']}" for r in bad]
    report = "\n".join(lines).rstrip() + "\n"

    data = {"overall": overall, "succeeded": len(ok), "failed": len(bad), "total": len(results),
            "agents": results}
    out: dict[str, Any] = {"report": report, "data": data, "answer": report}
    if not ok:                      # nothing usable: the A2A task itself fails
        out["error"] = report
    return out


def build_graph(agents: list[AgentSpec]):
    builder = StateGraph(OrchestratorState)
    previous = START
    for spec in agents:
        builder.add_node(spec.key, _make_node(spec))
        builder.add_edge(previous, spec.key)
        previous = spec.key
    builder.add_node("combine", combine_results)
    builder.add_edge(previous, "combine")
    builder.add_edge("combine", END)
    return builder.compile()


def build_logic(agents: list[AgentSpec] | None = None) -> LangGraphLogic:
    return LangGraphLogic(build_graph(agents or DEFAULT_AGENTS),
                          input_key="question", output_key="answer",
                          data_key="data", error_key="error")


logic = build_logic()   # used by agent.yaml: examples.agent_orchestrator.graph:logic
