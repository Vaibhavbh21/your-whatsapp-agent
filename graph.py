import logging
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from agents_config import rag_agent, send_agent, whatsapp_agent

log = logging.getLogger(__name__)


class State(TypedDict):
    question: str
    answer: str
    status: str
    # Id of the last incoming message already handled, so it is not answered twice.
    last_message_id: Optional[str]


def whatsapp_node(state):
    log.debug("[WhatsApp Agent] checking for a new question")
    result = whatsapp_agent(state.get("last_message_id"))
    if result["status"] == "QUESTION_FOUND":
        log.info("Question: %s", result["question"])
    elif result["status"] == "NOT_A_QUESTION":
        log.info("Latest message is not a question, skipping it")
    return {
        "question": result["question"],
        "status": result["status"],
        "last_message_id": result["message_id"],
    }


def rag_node(state):
    log.info("[RAG Agent] answering from the PDF")
    answer = rag_agent(state["question"])
    log.info("Answer: %s", answer)
    return {"answer": answer, "status": "ANSWER_GENERATED"}


def send_node(state):
    log.info("[Send Agent] sending the answer")
    send_agent(state["answer"])
    return {"status": "SENT"}


def route_after_whatsapp(state):
    """Only go on to answer when a real question was found."""
    return "rag" if state["status"] == "QUESTION_FOUND" else END


builder = StateGraph(State)
builder.add_node("whatsapp", whatsapp_node)
builder.add_node("rag", rag_node)
builder.add_node("send", send_node)

builder.add_edge(START, "whatsapp")
builder.add_conditional_edges("whatsapp", route_after_whatsapp, ["rag", END])
builder.add_edge("rag", "send")
builder.add_edge("send", END)

graph = builder.compile()
