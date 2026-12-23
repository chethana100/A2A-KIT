"""Orchestrator tests. Stand-in agents only: no Gemini, no quota used."""
import time

import pytest

from a2a_kit import Failed, Final, NeedInput
from a2a_kit.client import RemoteAgent
from examples.agent_orchestrator.graph import AgentSpec, build_logic, classify_failure

QUOTA = "Gemini request failed: 429 RESOURCE_EXHAUSTED. You exceeded your current quota."
OVERLOAD = "Gemini request failed: 503 UNAVAILABLE. The model is overloaded."
DEAD = "http://127.0.0.1:1"          # nothing listens here


def good(label, seen=None):
    async def agent(task):
        if seen is not None:
            seen.append(task.text)
        return Final(text=f"{label} answer")
    return agent


def bad(message):
    async def agent(task):
        return Failed(message)
    return agent


def specs(*pairs, timeout=10.0):
    """pairs: (key, name, url)"""
    return [AgentSpec(k, n, u, "Q: {question}\n{context}", timeout=timeout) for k, n, u in pairs]


async def run(serve, agents, question="What is AI?"):
    orch = serve(build_logic(agents))
    async with RemoteAgent(orch.url) as o:
        return await o.ask(question)


# ---- the five scenarios ---------------------------------------------------
async def test_all_agents_succeed(serve):
    a, b, c = serve(good("A")), serve(good("B")), serve(good("C"))
    rep = await run(serve, specs(("a", "Agent A", a.url), ("b", "Agent B", b.url), ("c", "Agent C", c.url)))
    assert rep.ok
    assert "3 of 3 agents succeeded (complete)" in rep.text
    assert rep.text.count("[OK]") == 3 and "[FAILED]" not in rep.text
    for label in "ABC":
        assert f"{label} answer" in rep.text
    assert rep.data[0]["overall"] == "complete" and rep.data[0]["succeeded"] == 3
    # LangGraph progress updates are preserved
    assert rep.progress == ["Step finished: a", "Step finished: b", "Step finished: c", "Step finished: combine"]


async def test_one_agent_fails_others_continue(serve):
    seen_c = []
    a, b, c = serve(good("A")), serve(bad(QUOTA)), serve(good("C", seen_c))
    rep = await run(serve, specs(("a", "Agent A", a.url), ("b", "Agent B", b.url), ("c", "Agent C", c.url)))
    assert rep.ok                                   # partial result is still a usable result
    assert "2 of 3 agents succeeded (partial)" in rep.text
    assert "[FAILED] Agent B - Gemini quota exceeded" in rep.text
    responses = rep.text.split("RESPONSES")[1].split("FAILURE DETAILS")[0]
    assert "A answer" in responses and "C answer" in responses
    assert "429" not in responses                   # the error is NOT shown as an analysis
    assert "A answer" in seen_c[0]                  # later agent got the good finding...
    assert "429" not in seen_c[0] and "RESOURCE_EXHAUSTED" not in seen_c[0]   # ...never the error
    assert rep.data[0]["agents"][1]["error_type"] == "quota_exceeded"


async def test_two_agents_fail(serve):
    a, b, c = serve(bad(OVERLOAD)), serve(good("B")), serve(bad(QUOTA))
    rep = await run(serve, specs(("a", "Agent A", a.url), ("b", "Agent B", b.url), ("c", "Agent C", c.url)))
    assert rep.ok and "1 of 3 agents succeeded (partial)" in rep.text
    assert "overloaded" in rep.text and "quota exceeded" in rep.text
    assert rep.data[0]["failed"] == 2


async def test_all_agents_fail_marks_task_failed(serve):
    a, b = serve(bad(OVERLOAD)), serve(bad(QUOTA))
    rep = await run(serve, specs(("a", "Agent A", a.url), ("b", "Agent B", b.url)))
    assert rep.state == "failed"                    # honest: nothing usable was produced
    assert "0 of 2 agents succeeded (failed)" in rep.text
    assert rep.text.count("[FAILED]") == 2 and "[OK]" not in rep.text
    assert "RESPONSES" not in rep.text


async def test_unreachable_agent_is_skipped(serve):
    a, c = serve(good("A")), serve(good("C"))
    rep = await run(serve, specs(("a", "Agent A", a.url), ("dead", "Offline Agent", DEAD), ("c", "Agent C", c.url)))
    assert rep.ok and "2 of 3 agents succeeded (partial)" in rep.text
    assert "[FAILED] Offline Agent - agent is not running or not reachable" in rep.text
    assert rep.data[0]["agents"][1]["error_type"] == "unreachable"
    assert "C answer" in rep.text


# ---- more failure modes ----------------------------------------------------
async def test_slow_agent_times_out_without_blocking_forever(serve):
    import asyncio
    async def slow(task):
        await asyncio.sleep(5)
        return "too late"
    s, a = serve(slow), serve(good("A"))
    started = time.monotonic()
    rep = await run(serve, [*specs(("slow", "Slow Agent", s.url), timeout=0.7), *specs(("a", "Agent A", a.url))])
    assert time.monotonic() - started < 4
    assert rep.ok and rep.data[0]["agents"][0]["error_type"] == "timeout"
    assert "A answer" in rep.text


async def test_empty_answer_is_a_failure_not_a_success(serve):
    async def empty(task):
        return Final(text="")
    e, a = serve(empty), serve(good("A"))
    rep = await run(serve, specs(("e", "Empty Agent", e.url), ("a", "Agent A", a.url)))
    assert rep.data[0]["agents"][0]["error_type"] == "empty_response"
    assert "1 of 2" in rep.text


async def test_agent_asking_a_question_counts_as_failure(serve):
    async def asks(task):
        return NeedInput("Which city?")
    q, a = serve(asks), serve(good("A"))
    rep = await run(serve, specs(("q", "Asking Agent", q.url), ("a", "Agent A", a.url)))
    assert rep.data[0]["agents"][0]["status"] == "failed"
    responses = rep.text.split("RESPONSES")[1].split("FAILURE DETAILS")[0]
    assert "Which city?" not in responses and "A answer" in responses


# ---- design properties -----------------------------------------------------
async def test_each_agent_called_exactly_once_and_no_extra_llm_call(serve):
    seen = []
    a, b = serve(good("A", seen)), serve(good("B", seen))
    await run(serve, specs(("a", "Agent A", a.url), ("b", "Agent B", b.url)))
    assert len(seen) == 2                           # combine step made no further agent calls


async def test_not_hardcoded_to_three_agents(serve):
    urls = [serve(good(f"N{i}")).url for i in range(5)]
    rep = await run(serve, specs(*[(f"n{i}", f"Agent {i}", u) for i, u in enumerate(urls)]))
    assert "5 of 5 agents succeeded (complete)" in rep.text
    one = serve(good("Solo"))
    rep = await run(serve, specs(("solo", "Solo Agent", one.url)))
    assert "1 of 1" in rep.text


async def test_curly_braces_in_question_do_not_break_prompts(serve):
    seen = []
    a = serve(good("A", seen))
    rep = await run(serve, specs(("a", "Agent A", a.url)), question="Explain {context} and {question} and {x}")
    assert rep.ok and "Explain {context} and {question} and {x}" in seen[0]


def test_failure_classification():
    cases = {
        "Cannot reach agent at http://x: refused": "unreachable",
        "No answer within 5 seconds (timeout)": "timeout",
        QUOTA: "quota_exceeded",
        OVERLOAD: "model_overloaded",
        "HTTP Error 401: Unauthorized": "authentication",
        "something odd": "agent_error",
    }
    for text, expected in cases.items():
        assert classify_failure(text) == expected, text


async def test_crashing_agent_keeps_its_failure_category(serve):
    async def crash(task):
        raise RuntimeError("429 RESOURCE_EXHAUSTED for project secret-project")
    x, a = serve(crash), serve(good("A"))
    rep = await run(serve, specs(("x", "Crashing Agent", x.url), ("a", "Agent A", a.url)))
    assert rep.data[0]["agents"][0]["error_type"] == "quota_exceeded"
    assert "secret-project" not in rep.text
