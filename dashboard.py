"""Streamlit dashboard for the a2a-kit multi-agent demo.

Run from the project folder:
    python -m streamlit run dashboard.py

Everything here talks to the REAL agents over A2A (no mock data). Tabs:
  1. Agents          - status of all six agents (online / offline) and their Agent Cards
  2. Test one agent  - send a message to any single agent
  3. Collaboration   - ask the orchestrator; it delegates to other agents over A2A
  4. Six-part demo   - the original discovery / direct / streaming / multi-turn /
                       delegation / security demo (Calculator + Trip Planner)
"""
from __future__ import annotations

import asyncio
import os
import time
from typing import Any

import streamlit as st

from a2a_kit.client import RemoteAgent

try:  # reuse the orchestrator's failure wording when available
    from examples.agent_orchestrator.graph import REASONS
except Exception:  # pragma: no cover
    REASONS = {}

# --------------------------------------------------------------------------
# The agents shown in the dashboard. To show another agent, add one line here.
# --------------------------------------------------------------------------
AGENTS = [
    {"key": "calculator", "name": "Calculator Agent", "framework": "Custom Python",
     "url": "http://127.0.0.1:9001", "secured": True, "example": "12*7 + 3"},
    {"key": "planner", "name": "Trip Planner Agent", "framework": "Custom Python",
     "url": "http://127.0.0.1:9002", "secured": True, "example": "Plan a 120 km trip"},
    {"key": "research", "name": "Gemini Research Agent", "framework": "Gemini (google-genai)",
     "url": "http://127.0.0.1:9003", "secured": False, "example": "What is machine learning?"},
    {"key": "langchain", "name": "Gemini LangChain Agent", "framework": "LangChain + Gemini",
     "url": "http://127.0.0.1:9004", "secured": False, "example": "Explain what an API is."},
    {"key": "langgraph", "name": "Gemini LangGraph Agent", "framework": "LangGraph + Gemini",
     "url": "http://127.0.0.1:9006", "secured": False, "example": "Analyze the benefits of remote work."},
    {"key": "orchestrator", "name": "Multi-Agent Orchestrator", "framework": "LangGraph + A2A client",
     "url": "http://127.0.0.1:9007", "secured": False, "example": "Analyze how AI can improve business marketing."},
]
BY_KEY = {a["key"]: a for a in AGENTS}
FRAMEWORK_OF = {a["key"]: a["framework"] for a in AGENTS}


def run_async(coro):
    """Run one async client operation from Streamlit's synchronous UI."""
    return asyncio.run(coro)


def short(text: str, limit: int = 400) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit] + "..."


# --------------------------------------------------------------------------
# A2A client helpers (all real network calls through a2a-kit)
# --------------------------------------------------------------------------
async def read_card(url: str, key: str | None):
    async with RemoteAgent(url, api_key=key) as agent:
        card = agent.card
        return {
            "name": card.name,
            "description": card.description,
            "version": card.version,
            "skills": [{"id": s.id, "name": s.name, "description": s.description} for s in card.skills],
            "streaming": card.capabilities.streaming,
        }


async def check_one(url: str, key: str | None) -> dict[str, Any]:
    started = time.monotonic()
    try:
        card = await asyncio.wait_for(read_card(url, key), timeout=8)
        return {"ok": True, "card": card, "seconds": round(time.monotonic() - started, 2)}
    except Exception as exc:
        return {"ok": False, "error": short(f"{type(exc).__name__}: {exc}", 300)}


async def check_all(urls: dict[str, str], key: str) -> dict[str, dict]:
    keys = list(urls)
    results = await asyncio.gather(*[
        check_one(urls[k], key if BY_KEY[k]["secured"] else None) for k in keys])
    return dict(zip(keys, results))


async def direct_call(url: str, key: str | None, prompt: str, timeout: float = 120):
    async with RemoteAgent(url, api_key=key, timeout=timeout) as agent:
        return await asyncio.wait_for(agent.ask(prompt), timeout=timeout)


async def collect_stream(url: str, key: str | None, prompt: str, timeout: float = 120):
    events = []

    async def go():
        async with RemoteAgent(url, api_key=key, timeout=timeout) as agent:
            async for event in agent.stream(prompt):
                events.append({"kind": event.kind, "state": event.state, "text": event.text,
                               "task_id": event.task_id, "context_id": event.context_id})
    await asyncio.wait_for(go(), timeout=timeout)
    return events


async def timed_ask(url: str, key: str | None, prompt: str, timeout: float) -> dict[str, Any]:
    """Ask one agent and return a plain result dict. Never raises."""
    started = time.monotonic()
    try:
        reply = await direct_call(url, key, prompt, timeout)
        return {"ok": bool(reply.ok), "state": reply.state, "text": reply.text or "",
                "data": reply.data, "progress": list(getattr(reply, "progress", []) or []),
                "seconds": round(time.monotonic() - started, 2), "error": ""}
    except Exception as exc:
        return {"ok": False, "state": "error", "text": "", "data": None, "progress": [],
                "seconds": round(time.monotonic() - started, 2),
                "error": short(f"{type(exc).__name__}: {exc}", 400)}


# ---- original six-part demo ----------------------------------------------
async def multi_turn(url: str, key: str):
    async with RemoteAgent(url, api_key=key) as agent:
        first = await agent.ask("convert 5 km")
        second = None
        if first.needs_input:
            second = await agent.ask("mi", context_id=first.context_id, task_id=first.task_id)
        return first, second


async def security_check(url: str):
    try:
        async with RemoteAgent(url, api_key="definitely-wrong-demo-key") as agent:
            reply = await agent.ask("1+1")
            return False, f"Unexpected response: {reply.state} - {reply.text}"
    except Exception as exc:
        return True, str(exc)


async def run_full_demo(calc_url: str, plan_url: str, key: str):
    results: dict[str, Any] = {}
    results["cards"] = {"calculator": await read_card(calc_url, key), "planner": await read_card(plan_url, key)}
    results["direct"] = await direct_call(calc_url, key, "12*7 + 3")
    results["stream"] = await collect_stream(calc_url, key, "convert 10 km to mi")
    results["multi"] = await multi_turn(calc_url, key)
    results["delegation"] = await collect_stream(plan_url, key, "Plan a 120 km trip")
    results["security"] = await security_check(calc_url)
    return results


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------
st.set_page_config(page_title="A2A Communication Dashboard", layout="wide")

st.markdown(
    """
    <style>
      .main .block-container {padding-top: 1.6rem; max-width: 1200px;}
      div[data-testid="stMetric"] {
        background: rgba(120, 120, 120, .07);
        border: 1px solid rgba(120, 120, 120, .18);
        padding: 14px 16px; border-radius: 12px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("A2A Communication Dashboard")
st.caption("Independent agents built with different frameworks, talking to each other through your a2a-kit module.")

for name, default in [("status", None), ("single", None), ("collab", None), ("demo", None)]:
    st.session_state.setdefault(name, default)

with st.sidebar:
    st.header("Connection settings")
    urls = {a["key"]: st.text_input(a["name"] + " URL", a["url"], key="url_" + a["key"]) for a in AGENTS}
    api_key = st.text_input(
        "Calculator / Planner API key",
        value=os.environ.get("CALC_API_KEY", "demo-secret-123"),
        type="password",
        help="Only the Calculator and Trip Planner use this. The Gemini agents need no key from the dashboard.",
    )
    st.caption("Each agent runs in its own terminal. Keep them running while you use this page.")
    check_button = st.button("Check all agents", use_container_width=True)

if check_button:
    with st.spinner("Contacting all six agents..."):
        st.session_state.status = run_async(check_all(urls, api_key))

status = st.session_state.status
tab_agents, tab_single, tab_collab, tab_demo = st.tabs(
    ["1 | Agents", "2 | Test one agent", "3 | Multi-agent collaboration", "4 | Six-part demo"])

# ---- Tab 1: agents ---------------------------------------------------------
with tab_agents:
    if status:
        online = sum(1 for r in status.values() if r["ok"])
        st.metric("Agents online", f"{online} of {len(AGENTS)}")
    else:
        st.info("Click **Check all agents** in the sidebar to see which agents are running.")
    cols = st.columns(3)
    for i, a in enumerate(AGENTS):
        r = status.get(a["key"]) if status else None
        with cols[i % 3]:
            with st.container(border=True):
                st.markdown(f"**{a['name']}**")
                st.caption(f"Framework: {a['framework']}")
                st.code(urls[a["key"]], language="text")
                if r is None:
                    st.markdown(":gray[Not checked yet]")
                elif r["ok"]:
                    st.markdown(f":green[ONLINE] ({r['seconds']}s)")
                    st.write(r["card"]["description"])
                    st.caption("Skills: " + ", ".join(s["id"] for s in r["card"]["skills"]))
                else:
                    st.markdown(":red[OFFLINE]")
                    st.caption(r["error"])

# ---- Tab 2: test one agent ---------------------------------------------------
with tab_single:
    st.write("Send a message to one agent directly, over A2A.")
    choice = st.selectbox("Agent", [a["key"] for a in AGENTS], format_func=lambda k: BY_KEY[k]["name"])
    agent = BY_KEY[choice]
    prompt = st.text_area("Message", value=agent["example"], key="prompt_" + choice, height=90)
    show_stream = st.checkbox("Show live stream events", value=False)
    if st.button("Send", type="primary", key="send_single"):
        akey = api_key if agent["secured"] else None
        with st.spinner(f"Waiting for {agent['name']}..."):
            res = run_async(timed_ask(urls[choice], akey, prompt, timeout=150))
            events = None
            if show_stream and res["error"] == "":
                try:
                    events = run_async(collect_stream(urls[choice], akey, prompt, timeout=150))
                except Exception as exc:
                    events = [{"kind": "error", "state": "error", "text": short(str(exc)), "task_id": "", "context_id": ""}]
        st.session_state.single = {"agent": choice, "res": res, "events": events}

    s = st.session_state.single
    if s:
        res = s["res"]
        a = BY_KEY[s["agent"]]
        c1, c2, c3 = st.columns(3)
        c1.metric("Agent", a["name"])
        c2.metric("Task state", res["state"])
        c3.metric("Time", f"{res['seconds']}s")
        if res["ok"]:
            st.success("Agent answered successfully.")
            st.markdown(res["text"] or "(no text returned)")
        else:
            st.error("This agent could not produce an answer.")
            detail = res["error"] or res["text"]
            st.code(short(detail, 900), language="text")
        if res["progress"]:
            st.caption("Progress reported by the agent: " + " > ".join(res["progress"]))
        if s["events"]:
            st.markdown("**Live stream events**")
            for ev in s["events"]:
                st.write(f"- {ev['kind']} / {ev['state']}" + (f": {short(ev['text'], 200)}" if ev["text"] else ""))

# ---- Tab 3: multi-agent collaboration ------------------------------------------
with tab_collab:
    st.write(
        "The **orchestrator** (LangGraph) asks the Research, LangChain and LangGraph agents one after another "
        "through A2A, passes good answers on to the next agent, and builds one report. "
        "If an agent fails, the others still run."
    )
    question = st.text_area("Question for the agents", "Analyze how AI can improve business marketing.", height=80)
    if st.button("Run multi-agent collaboration", type="primary", key="run_collab"):
        with st.spinner("The orchestrator is contacting the agents. This can take up to a minute or two..."):
            st.session_state.collab = run_async(timed_ask(urls["orchestrator"], None, question, timeout=420))

    c = st.session_state.collab
    if c:
        payload = c["data"][0] if c["data"] else None
        if c["error"] and not payload:
            st.error("Could not complete the collaboration. Is the orchestrator running on its port?")
            st.code(c["error"], language="text")
        else:
            if payload:
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Overall", payload["overall"])
                m2.metric("Succeeded", int(payload["succeeded"]))
                m3.metric("Failed", int(payload["failed"]))
                m4.metric("Total time", f"{c['seconds']}s")

            st.markdown("#### Orchestrator trace")
            if c["progress"]:
                st.write(" -> ".join(c["progress"]))
            st.caption("Each step is one agent contacted over A2A, followed by the final 'combine' step.")

            if payload:
                st.markdown("#### Per-agent result")
                for ag in payload["agents"]:
                    fw = FRAMEWORK_OF.get(ag["key"], "")
                    if ag["status"] == "success":
                        st.markdown(f":green[SUCCESS] **{ag['name']}**  ({fw}, {ag['seconds']}s)")
                    else:
                        why = REASONS.get(ag["error_type"], ag["error_type"])
                        st.markdown(f":red[FAILED] **{ag['name']}**  ({fw}) - {why}")

                st.markdown("#### Individual responses")
                for ag in payload["agents"]:
                    if ag["status"] == "success":
                        with st.expander(f"{ag['name']} - answer", expanded=False):
                            st.markdown(ag["text"])
                    else:
                        with st.expander(f"{ag['name']} - error details", expanded=False):
                            st.code(ag["error"], language="text")
                            st.caption(f"Error type: {ag['error_type']}   |   URL: {ag['url']}")

            st.markdown("#### Combined report")
            if c["ok"]:
                with st.expander("Show the full combined report", expanded=False):
                    st.text(c["text"])
            else:
                st.error("No agent produced a usable answer, so the orchestrator marked the whole task as failed.")
                st.text(c["text"])

# ---- Tab 4: original six-part demo ------------------------------------------------
with tab_demo:
    st.write("Runs the original six scenarios on the Calculator and Trip Planner agents.")
    if st.button("Run all six demo scenarios", type="primary", use_container_width=True, key="run_demo"):
        try:
            with st.spinner("Running discovery, calls, streaming, delegation and security checks..."):
                st.session_state.demo = run_async(run_full_demo(urls["calculator"], urls["planner"], api_key))
        except Exception as exc:
            st.session_state.demo = None
            st.error(f"Demo stopped: {exc}")

    demo = st.session_state.demo
    if demo:
        st.success("Demo run finished. Review each section below.")
        t = st.tabs(["1 Discovery", "2 Direct call", "3 Streaming", "4 Multi-turn", "5 Delegation", "6 Security"])

        with t[0]:
            left, right = st.columns(2)
            for col, label, key_name in [(left, "Calculator Agent", "calculator"), (right, "Trip Planner Agent", "planner")]:
                card = demo["cards"][key_name]
                with col:
                    st.markdown(f"**{label}**")
                    st.write(card["description"])
                    st.write(f"Version: `{card['version']}`")
                    st.write(f"Streaming: **{card['streaming']}**")
                    st.write("Skills:")
                    for skill in card["skills"]:
                        st.markdown(f"- `{skill['id']}` - {skill['description']}")

        with t[1]:
            reply = demo["direct"]
            st.metric("Calculator result", reply.text or "(no text returned)")
            st.caption(f"Task state: {reply.state}")

        with t[2]:
            st.markdown("**Live stream captured from the Calculator Agent**")
            for event in demo["stream"]:
                label = f"{event['kind']} / {event['state']}"
                if event["state"] == "completed":
                    st.success(f"{label}: {event['text']}")
                elif event["text"]:
                    st.info(f"{label}: {event['text']}")
                else:
                    st.write(f"- {label}")

        with t[3]:
            first, second = demo["multi"]
            st.markdown("**First message**")
            st.warning(f"{first.state}: {first.text}")
            if second:
                st.markdown("**Follow-up answer: `mi`**")
                st.success(f"{second.state}: {second.text}")
            else:
                st.info("The agent did not request another turn in this run.")

        with t[4]:
            st.markdown("**Trip Planner -> Calculator delegation**")
            for event in demo["delegation"]:
                label = f"{event['kind']} / {event['state']}"
                if event["text"]:
                    (st.success if event["kind"] == "artifact" else st.info)(f"{label}: {event['text']}")
                else:
                    st.write(f"- {label}")
            st.caption("The Planner's logic calls the Calculator Agent; the dashboard does not calculate the trip itself.")

        with t[5]:
            rejected, detail = demo["security"]
            if rejected:
                st.success("Incorrect API key rejected, as expected.")
                st.code(detail[:500], language="text")
            else:
                st.error(detail)

        st.divider()
        st.subheader("Execution summary")
        summary = st.columns(6)
        for col, label in zip(summary, ["Discovery", "Direct call", "Streaming", "Multi-turn", "Delegation", "Security"]):
            col.metric(label, "Done")
