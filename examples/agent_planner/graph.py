"""The SAME planner idea, but the brain is a LangGraph graph. Only this file and
agent_langgraph.yaml differ -- the A2A module code is untouched."""
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from a2a_kit.adapters.langgraph import LangGraphLogic


class State(TypedDict, total=False):
    question: str
    km: float
    answer: str


def parse(state: State):
    m = re.search(r"([\d.]+)\s*km", state["question"].lower())
    return {"km": float(m[1])} if m else {"answer": "Tell me a distance in km."}


def route(state: State):
    return "plan" if "km" in state else END


def plan(state: State):
    miles = state["km"] / 1.609344
    return {"answer": f"LangGraph plan: {state['km']:g} km is about {miles:.2f} miles."}


def build():
    g = StateGraph(State)
    g.add_node("parse", parse)
    g.add_node("plan", plan)
    g.add_edge(START, "parse")
    g.add_conditional_edges("parse", route, {"plan": "plan", END: END})
    g.add_edge("plan", END)
    return g.compile()


logic = LangGraphLogic(build(), input_key="question", output_key="answer")
