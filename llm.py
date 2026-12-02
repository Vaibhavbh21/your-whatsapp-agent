"""Create the chat model and embeddings for the chosen AI provider."""

from config import PROVIDERS, load_api_key


def _require_key(provider):
    key = load_api_key(provider)
    if not key:
        raise RuntimeError(
            f"No API key for {PROVIDERS[provider]['label']}. "
            "Add it on the setup screen."
        )
    return key


def make_chat_model(settings):
    provider = settings["provider"]
    key = _require_key(provider)
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=settings["chat_model"], google_api_key=key)

    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=settings["chat_model"], api_key=key)


def make_embeddings(settings):
    provider = settings["provider"]
    key = _require_key(provider)
    if provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=settings["embedding_model"], google_api_key=key
        )

    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=settings["embedding_model"], api_key=key)
