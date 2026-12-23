"""A LangChain agent-style chain served over A2A. Uses no LLM key: a RunnableLambda
stands in for the model, and one step calls ANOTHER A2A agent as a LangChain tool."""
import os
import re

from langchain_core.runnables import RunnableLambda
from langchain_core.tools import StructuredTool

from a2a_kit.adapters.langchain import LangChainLogic
from a2a_kit.client import RemoteAgent


def make_calculator_tool(url: str, key_env: str = "CALC_API_KEY") -> StructuredTool:
    """Wrap a remote A2A agent as an ordinary LangChain tool."""
    async def calculator_agent(request: str) -> str:
        """Ask the remote Calculator Agent to do maths or convert distance units."""
        async with RemoteAgent(url, api_key=os.environ.get(key_env)) as agent:
            return (await agent.ask(request)).text
    return StructuredTool.from_function(coroutine=calculator_agent, name="calculator_agent",
                                        description=calculator_agent.__doc__)


def build_logic(calculator_url: str = "http://127.0.0.1:9001") -> LangChainLogic:
    tool = make_calculator_tool(calculator_url)

    async def run(inp: dict) -> dict:
        reply = await tool.ainvoke({"request": f"convert {inp['km']} km to mi"})
        return {"answer": f"LangChain says: {reply}"}

    chain = RunnableLambda(lambda q: {"km": re.search(r"([\d.]+)\s*km", q).group(1)}) | RunnableLambda(run)
    return LangChainLogic(chain, output_key="answer")


# module-level object so agent_langchain.yaml can load it with `use: ...chain:logic`
logic = build_logic()
