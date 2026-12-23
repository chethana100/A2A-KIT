import os

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI

from a2a_kit.adapters.langchain import LangChainLogic


def build_logic():

    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        temperature=0.3
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful AI research assistant. Give clear, accurate and well-structured answers."),
        ("human", "{question}")
    ])

    chain = prompt | model | StrOutputParser()

    return LangChainLogic(
        chain,
        input_key="question"
    )


logic = build_logic()