import warnings

from pydantic import BaseModel, Field

# Harmless noise from langchain-openai's structured output parsing.
warnings.filterwarnings("ignore", message="Pydantic serializer warnings")

from pdf_rag import get_chat_model
from tools import answer_from_pdf, read_whatsapp, send_whatsapp

# How many earlier messages to show the model, so it can understand
# short follow-ups like "and in 2024?".
CONTEXT_MESSAGES = 10


class QuestionCheck(BaseModel):
    is_question: bool = Field(
        description="True only if the latest message asks something that needs an answer."
    )
    question: str = Field(
        description="The latest message exactly as written if it is a question, otherwise empty."
    )


def whatsapp_agent(last_message_id=None):
    """Find a new, unanswered question in the chat.

    Returns a dict with status NO_NEW_MESSAGE, NOT_A_QUESTION or QUESTION_FOUND,
    plus the message_id and question.
    """
    messages = read_whatsapp.invoke({})
    if not messages:
        return {"status": "NO_NEW_MESSAGE", "message_id": last_message_id, "question": ""}

    latest = messages[-1]

    # Our own message is last (e.g. the answer we just sent), or we have
    # already handled this message: nothing to do.
    if latest["direction"] == "out" or latest["id"] == last_message_id:
        return {"status": "NO_NEW_MESSAGE", "message_id": last_message_id, "question": ""}

    history = "\n".join(
        f"{'Them' if m['direction'] == 'in' else 'Me'}: {m['text']}"
        for m in messages[-CONTEXT_MESSAGES:-1]
    )

    prompt = f"""
You check WhatsApp messages for questions.

Earlier messages, for context only:
{history or "(none)"}

Latest message:
{latest["text"]}

Decide whether the latest message is a question that needs an answer.
Greetings, thanks and statements are not questions.
If it is a question, return it exactly as written. Do not answer it or change it.
"""

    result = get_chat_model().with_structured_output(QuestionCheck).invoke(prompt)

    if result.is_question and result.question.strip():
        return {
            "status": "QUESTION_FOUND",
            "message_id": latest["id"],
            "question": result.question.strip(),
        }
    return {"status": "NOT_A_QUESTION", "message_id": latest["id"], "question": ""}


def rag_agent(question):
    return answer_from_pdf.invoke({"question": question})


def send_agent(answer):
    return send_whatsapp.invoke({"answer": answer})
