"""Settings shared by the bot and the setup screen.

Non-secret settings live in settings.json; API keys live in .env.
Both are written by the setup screen (app.py), so users never edit files.
"""

import json
import os
from pathlib import Path

from dotenv import load_dotenv, set_key

APP_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = APP_DIR / "settings.json"
ENV_FILE = APP_DIR / ".env"
DOCUMENTS_DIR = APP_DIR / "documents"
CACHE_DIR = APP_DIR / ".index_cache"
LOG_DIR = APP_DIR / "logs"
LOG_FILE = LOG_DIR / "bot.log"
PID_FILE = APP_DIR / "bot.pid"
STOP_FILE = APP_DIR / "bot.stop"
# A Chrome profile just for the bot, so the WhatsApp login is remembered
# and the user's normal Chrome is left alone.
CHROME_PROFILE_DIR = APP_DIR / "chrome-profile"

PROVIDERS = {
    "gemini": {
        "label": "Google Gemini (free tier)",
        "key_env": "GOOGLE_API_KEY",
        "key_url": "https://aistudio.google.com/apikey",
        "chat_model": "gemini-2.5-flash",
        "embedding_model": "models/gemini-embedding-001",
    },
    "openai": {
        "label": "OpenAI (paid)",
        "key_env": "OPENAI_API_KEY",
        "key_url": "https://platform.openai.com/api-keys",
        "chat_model": "gpt-5.4-nano",
        "embedding_model": "text-embedding-3-small",
    },
}

DEFAULT_SETTINGS = {
    "business_name": "",
    "provider": "gemini",
    "chat_model": "",        # empty = the provider's default above
    "embedding_model": "",   # empty = the provider's default above
    "chat_name": "",         # empty = whichever chat is at the top of the list
    "poll_seconds": 10,
    "multi_query": False,    # extra AI calls per question: better recall, slower
    "compression": False,    # extra AI calls per question: shorter context, slower
}

for folder in (DOCUMENTS_DIR, LOG_DIR):
    folder.mkdir(exist_ok=True)


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    provider = PROVIDERS.get(settings["provider"], PROVIDERS["gemini"])
    settings["chat_model"] = settings["chat_model"] or provider["chat_model"]
    settings["embedding_model"] = settings["embedding_model"] or provider["embedding_model"]
    return settings


def save_settings(settings):
    data = {key: settings.get(key, value) for key, value in DEFAULT_SETTINGS.items()}
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_api_key(provider):
    load_dotenv(ENV_FILE, override=True)
    return os.getenv(PROVIDERS[provider]["key_env"], "")


def save_api_key(provider, key):
    ENV_FILE.touch(exist_ok=True)
    set_key(str(ENV_FILE), PROVIDERS[provider]["key_env"], key.strip())
    os.environ[PROVIDERS[provider]["key_env"]] = key.strip()


def list_documents():
    return sorted(DOCUMENTS_DIR.glob("*.pdf"))
