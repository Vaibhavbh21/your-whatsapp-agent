"""Answer questions from the PDFs in the documents/ folder.

Hybrid search (meaning-based FAISS + keyword BM25). The index is saved to
disk and rebuilt only when the documents, provider or embedding model change.
"""

import hashlib
import logging

from langchain_classic.retrievers import (
    ContextualCompressionRetriever,
    EnsembleRetriever,
    MultiQueryRetriever,
)
from langchain_classic.retrievers.document_compressors import LLMChainExtractor
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CACHE_DIR, list_documents, load_settings
from llm import make_chat_model, make_embeddings

log = logging.getLogger(__name__)

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

NOT_FOUND_ANSWER = "Sorry, I couldn't find that in our documents."

ANSWER_PROMPT = ChatPromptTemplate.from_template(
    """
You are the WhatsApp assistant for {business}. Speak about {business} in the
third person, as its assistant; never pretend to be a person named in the documents.

Answer the question using only the provided context.
Do not invent information. Do not give suggestions or advice of your own.
Do not add greetings. Keep it short enough for a WhatsApp message.
Use WhatsApp formatting only: *bold* with single asterisks, "- " for lists.
No Markdown (no **double asterisks**, # headings or tables).
If the context does not contain the answer, reply exactly: {not_found}

Question:
{question}

Context:
{context}
"""
)

_cache = {"signature": None, "retriever": None, "llm": None}


def _signature(settings, documents):
    digest = hashlib.sha256()
    digest.update(
        f"{settings['provider']}|{settings['embedding_model']}|{CHUNK_SIZE}|{CHUNK_OVERLAP}".encode()
    )
    for path in documents:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _build(settings, documents, signature):
    pages = []
    for path in documents:
        pages.extend(PyMuPDFLoader(file_path=str(path)).load())
    chunks = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    ).split_documents(pages)
    if not chunks:
        raise RuntimeError("The PDFs contain no readable text (scanned images?).")

    embeddings = make_embeddings(settings)
    index_path = CACHE_DIR / signature
    if index_path.exists():
        log.info("Loading saved index")
        # Safe: this index was written by this program on this computer.
        store = FAISS.load_local(
            str(index_path), embeddings, allow_dangerous_deserialization=True
        )
    else:
        log.info("Indexing %d chunks from %d PDF(s), first time only", len(chunks), len(documents))
        store = FAISS.from_documents(documents=chunks, embedding=embeddings)
        index_path.parent.mkdir(parents=True, exist_ok=True)
        store.save_local(str(index_path))

    llm = make_chat_model(settings)
    retriever = EnsembleRetriever(
        retrievers=[store.as_retriever(), BM25Retriever.from_documents(chunks)],
        weights=[0.7, 0.3],
    )
    if settings["multi_query"]:
        retriever = MultiQueryRetriever.from_llm(retriever=retriever, llm=llm)
    if settings["compression"]:
        retriever = ContextualCompressionRetriever(
            base_retriever=retriever, base_compressor=LLMChainExtractor.from_llm(llm)
        )
    return retriever, llm


def _get(settings):
    documents = list_documents()
    if not documents:
        raise RuntimeError("No PDFs found. Add at least one PDF on the setup screen.")
    signature = _signature(settings, documents) + (
        f"-mq{int(settings['multi_query'])}-c{int(settings['compression'])}-{settings['chat_model']}"
    )
    if _cache["signature"] != signature:
        retriever, llm = _build(settings, documents, signature.split("-")[0])
        _cache.update(signature=signature, retriever=retriever, llm=llm)
    return _cache["retriever"], _cache["llm"]


def get_chat_model():
    return _get(load_settings())[1]


def answer_question(question):
    """Answer a question using only the PDFs in documents/."""
    settings = load_settings()
    retriever, llm = _get(settings)
    docs = retriever.invoke(question)
    context = "\n\n".join(doc.page_content for doc in docs).strip()
    if not context:
        return NOT_FOUND_ANSWER

    prompt = ANSWER_PROMPT.format(
        business=settings["business_name"] or "this business",
        question=question,
        context=context,
        not_found=NOT_FOUND_ANSWER,
    )
    content = llm.invoke(prompt).content
    if isinstance(content, list):  # some providers return content blocks
        content = "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return content.strip()
