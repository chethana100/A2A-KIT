import json

import httpx
import pytest
from pydantic import ValidationError

from a2a_kit import AgentConfig, Failed, Final, NeedInput, Progress
from a2a_kit.client import RemoteAgent, RemoteAgentError

from tests.conftest import base_cfg


# ---- config / card ---------------------------------------------------------
def test_config_requires_a_skill():
    cfg = base_cfg(); cfg["skills"] = []
    with pytest.raises(ValidationError):
        AgentConfig.model_validate(cfg)


def test_config_rejects_unknown_settings():
    with pytest.raises(ValidationError, match="auht"):
        AgentConfig.model_validate(base_cfg(auht={"type": "api_key"}))
    with pytest.raises(ValidationError, match="key_evn"):
        AgentConfig.model_validate(base_cfg(auth={"type": "api_key", "key_evn": "MY_KEY"}))


def test_card_is_v1_shaped(serve):
    async def logic(task): return "hi"
    r = serve(logic)
    card = httpx.get(r.url + "/.well-known/agent-card.json").json()
    for field in ("name", "description", "supportedInterfaces", "version", "capabilities",
                  "defaultInputModes", "defaultOutputModes", "skills"):
        assert field in card, field
    iface = card["supportedInterfaces"][0]
    assert iface["protocolBinding"] == "JSONRPC" and iface["protocolVersion"] == "1.0"
    assert iface["url"] == r.url + "/a2a"
    assert card["skills"][0]["tags"]


# ---- the three ways to supply logic ---------------------------------------
async def test_plain_async_function(serve):
    async def logic(task): return f"echo: {task.text}"
    async with RemoteAgent(serve(logic).url) as a:
        rep = await a.ask("hello")
    assert rep.ok and rep.text == "echo: hello"


async def test_async_generator_streams_progress_then_artifact(serve):
    async def logic(task):
        yield Progress("step 1")
        yield Progress("step 2")
        yield Final(text="done", data={"n": 7})
    async with RemoteAgent(serve(logic).url) as a:
        events = [e async for e in a.stream("go")]
        rep = await a.ask("go")
    states = [e.state for e in events]
    assert states[-1] == "completed" and "working" in states
    assert [e.text for e in events if e.kind == "status" and e.text] == ["step 1", "step 2"]
    assert rep.progress == ["step 1", "step 2"]
    assert rep.text == "done" and rep.data == [{"n": 7.0}]


async def test_object_with_handle_method(serve):
    class Agent:
        async def handle(self, task):
            yield Final(text="object ok")
    async with RemoteAgent(serve(Agent()).url) as a:
        assert (await a.ask("x")).text == "object ok"


# ---- task lifecycle ---------------------------------------------------------
async def test_input_required_then_resume_sees_history(serve):
    async def logic(task):
        if not task.history:
            yield NeedInput("which city?")
        else:
            yield Final(text=f"{task.history[0].text} / {task.history[-1].text} / {task.text}")
    async with RemoteAgent(serve(logic).url) as a:
        r1 = await a.ask("weather")
        assert r1.needs_input and r1.text == "which city?"
        r2 = await a.ask("Pune", context_id=r1.context_id, task_id=r1.task_id)
    assert r2.ok and r2.text == "weather / which city? / Pune"


async def test_failed_update(serve):
    async def logic(task): return Failed("nope")
    async with RemoteAgent(serve(logic).url) as a:
        rep = await a.ask("x")
    assert rep.state == "failed" and rep.text == "nope"


async def test_crashing_logic_becomes_failed_task_not_a_broken_server(serve):
    async def logic(task):
        if task.text == "boom":
            raise ValueError("kaboom")
        return "fine"
    async with RemoteAgent(serve(logic).url) as a:
        bad = await a.ask("boom")
        good = await a.ask("ok")
    assert bad.state == "failed" and bad.text == "Agent error: internal error"   # details stay in the server log
    assert good.ok


# ---- security ---------------------------------------------------------------
async def test_api_key_required_but_card_is_public(serve, monkeypatch):
    monkeypatch.setenv("T_KEY", "s3cret")
    async def logic(task): return "secret data"
    r = serve(logic, auth={"type": "api_key", "key_env": "T_KEY"})
    assert httpx.get(r.url + "/.well-known/agent-card.json").status_code == 200
    assert "apiKey" in httpx.get(r.url + "/.well-known/agent-card.json").json()["securitySchemes"]
    async with RemoteAgent(r.url, api_key="s3cret") as a:
        assert (await a.ask("x")).text == "secret data"
    with pytest.raises(RemoteAgentError):
        async with RemoteAgent(r.url, api_key="wrong") as a:
            await a.ask("x")
    assert httpx.post(r.url + "/a2a", json={}).status_code == 401


def test_api_key_auth_fails_fast_when_env_missing(monkeypatch):
    from a2a_kit.server import build_app
    monkeypatch.delenv("NOPE_KEY", raising=False)
    cfg = AgentConfig.model_validate(base_cfg(auth={"type": "api_key", "key_env": "NOPE_KEY"}))
    with pytest.raises(RuntimeError, match="NOPE_KEY"):
        build_app(cfg, lambda t: "x")


async def test_unreachable_agent_gives_clear_error():
    with pytest.raises(RemoteAgentError, match="Cannot reach"):
        async with RemoteAgent("http://127.0.0.1:1") as a:
            await a.ask("x")


# ---- two independent agents (the real demo scenario) ------------------------
async def test_agent_delegates_to_another_agent(serve, monkeypatch):
    monkeypatch.setenv("CALC_API_KEY", "k")
    from examples.agent_calculator.logic import CalculatorAgent
    from examples.agent_planner.logic import PlannerAgent
    calc = serve(CalculatorAgent(), auth={"type": "api_key", "key_env": "CALC_API_KEY"})
    planner = serve(PlannerAgent(calculator_url=calc.url))
    async with RemoteAgent(planner.url) as p:
        rep = await p.ask("Plan a 120 km trip")
    assert rep.ok and "74.56 mi" in rep.text and "9.6 litres" in rep.text
    assert len(rep.progress) == 2


async def test_planner_reports_when_calculator_is_down(serve):
    from examples.agent_planner.logic import PlannerAgent
    planner = serve(PlannerAgent(calculator_url="http://127.0.0.1:1"))
    async with RemoteAgent(planner.url) as p:
        rep = await p.ask("Plan a 10 km trip")
    assert rep.state == "failed" and "Could not reach" in rep.text


# ---- framework adapter: LangGraph -------------------------------------------
async def test_langgraph_agent_served_over_a2a(serve):
    pytest.importorskip("langgraph")
    from examples.agent_planner.graph import logic
    async with RemoteAgent(serve(logic).url) as a:
        rep = await a.ask("Plan a 100 km trip")
        bad = await a.ask("go somewhere")
    assert rep.ok and "62.14 miles" in rep.text
    assert rep.progress == ["Step finished: parse", "Step finished: plan"]
    assert bad.ok and "distance in km" in bad.text


# ---- framework adapter: LangChain -------------------------------------------
async def test_langchain_chain_served_over_a2a(serve):
    pytest.importorskip("langchain_core")
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate
    from a2a_kit.adapters.langchain import LangChainLogic
    chain = (ChatPromptTemplate.from_template("Q: {question}")
             | FakeListChatModel(responses=["Paris"]) | StrOutputParser())
    async with RemoteAgent(serve(LangChainLogic(chain, input_key="question")).url) as a:
        rep = await a.ask("Capital of France?")
    assert rep.ok and rep.text == "Paris"


async def test_langchain_tool_calls_another_a2a_agent(serve, monkeypatch):
    pytest.importorskip("langchain_core")
    monkeypatch.setenv("CALC_API_KEY", "k")
    from examples.agent_calculator.logic import CalculatorAgent
    from examples.agent_planner.chain import build_logic
    calc = serve(CalculatorAgent(), auth={"type": "api_key", "key_env": "CALC_API_KEY"})
    lc = serve(build_logic(calc.url))
    async with RemoteAgent(lc.url) as a:
        rep = await a.ask("Plan a trip of 50 km please")
    assert rep.ok and "31.07 mi" in rep.text and rep.text.startswith("LangChain says")


# ---- peers, persistence, cancel ---------------------------------------------
async def test_peer_registry_builds_authenticated_client(serve, monkeypatch):
    monkeypatch.setenv("PEER_KEY", "pk")
    async def logic(task): return "peer ok"
    target = serve(logic, auth={"type": "api_key", "key_env": "PEER_KEY"})
    caller = AgentConfig.model_validate(base_cfg(peers={"other": {"url": target.url, "key_env": "PEER_KEY"}}))
    async with caller.peer("other") as p:
        assert (await p.ask("x")).text == "peer ok"
    with pytest.raises(KeyError, match="unknown peer"):
        caller.peer("missing")


async def test_sqlite_task_store_survives_restart(tmp_path):
    from tests.conftest import Running
    db = str(tmp_path / "tasks.db")
    async def logic(task): return "persisted"
    with Running(base_cfg(task_store="sqlite", sqlite_path=db), logic) as r1:
        async with RemoteAgent(r1.url) as a:
            rep = await a.ask("save me")
    with Running(base_cfg(task_store="sqlite", sqlite_path=db), logic) as r2:   # brand-new server, same file
        async with RemoteAgent(r2.url) as a:
            again = await a.get_task(rep.task_id)
    assert again.state == "completed" and again.text == "persisted"


async def test_cancel_running_task(serve):
    import asyncio
    async def logic(task):
        yield Progress("started")
        await asyncio.sleep(30)
        yield Final(text="too late")
    async with RemoteAgent(serve(logic).url) as a:
        stream = a.stream("long job")
        task_id = None
        async for ev in stream:
            task_id = ev.task_id or task_id
            if ev.text == "started":
                break
        res = await a.cancel(task_id)
        await stream.aclose()
        assert res.state == "canceled"
        assert (await a.get_task(task_id)).state == "canceled"


@pytest.mark.parametrize("message, phrase", [
    ("429 RESOURCE_EXHAUSTED for project secret-project", "quota exceeded"),
    ("503 UNAVAILABLE at 10.0.0.5", "overloaded"),
    ("401 bad key s3cret-key", "authentication"),
    ("db password=s3cret-key at /srv/app", "internal error"),
])
def test_public_error_never_contains_exception_text(message, phrase):
    from a2a_kit.errors import public_error
    text = public_error(RuntimeError(message))
    assert phrase in text
    for private in ("secret-project", "10.0.0.5", "s3cret-key", "/srv/app"):
        assert private not in text
