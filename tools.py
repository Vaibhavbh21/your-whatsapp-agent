from langchain_core.tools import tool

from pdf_rag import answer_question
from whatsapp_chat import read_messages, send_message


@tool
def read_whatsapp():
    """Read messages from the WhatsApp chat, oldest first."""
    return read_messages()


@tool
def answer_from_pdf(question: str):
    """Answer a question using the business's PDF documents."""
    return answer_question(question)


@tool
def send_whatsapp(answer: str):
    """Send the answer to the WhatsApp chat."""
    send_message(answer)
    return "Message sent successfully."
