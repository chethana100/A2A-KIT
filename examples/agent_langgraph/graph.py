import os
from typing import TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END
from a2a_kit.adapters.langgraph import LangGraphLogic


def to_text(content):
    """Gemini may return a plain string or a list of content blocks; always return plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part if isinstance(part, str) else part.get("text", "")
            for part in content
        )
    return str(content)

class AnalysisState(TypedDict):
    question: str
    category: str
    analysis: str
    answer: str


model = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    temperature=0.3
)


async def classify_question(state: AnalysisState):
    prompt = f"""
Classify this question into exactly one category:
technology, business, or general.

Question: {state['question']}

Return only the category name.
"""
    response = await model.ainvoke(prompt)
    category = str(to_text(response.content)).strip().lower()

    if category not in ["technology", "business", "general"]:
        category = "general"

    return {"category": category}


async def technology_analysis(state: AnalysisState):
    response = await model.ainvoke(
        f"Analyze this technology question clearly: {state['question']}"
    )
    return {"analysis": to_text(response.content)}


async def business_analysis(state: AnalysisState):
    response = await model.ainvoke(
        f"Analyze this business question clearly: {state['question']}"
    )
    return {"analysis": to_text(response.content)}


async def general_analysis(state: AnalysisState):
    response = await model.ainvoke(
        f"Answer this question clearly: {state['question']}"
    )
    return {"analysis": to_text(response.content)}


async def final_response(state: AnalysisState):
    response = await model.ainvoke(
        f"Prepare a clear final answer based on this analysis:\n{state['analysis']}"
    )
    return {"answer": to_text(response.content)}


def route_question(state: AnalysisState):
    return state["category"]


builder = StateGraph(AnalysisState)

builder.add_node("classify", classify_question)
builder.add_node("technology", technology_analysis)
builder.add_node("business", business_analysis)
builder.add_node("general", general_analysis)
builder.add_node("final", final_response)

builder.add_edge(START, "classify")

builder.add_conditional_edges(
    "classify",
    route_question,
    {
        "technology": "technology",
        "business": "business",
        "general": "general"
    }
)

builder.add_edge("technology", "final")
builder.add_edge("business", "final")
builder.add_edge("general", "final")
builder.add_edge("final", END)

graph = builder.compile()

logic = LangGraphLogic(
    graph,
    input_key="question",
    output_key="answer"
)
