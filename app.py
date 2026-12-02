"""Setup screen: settings, documents, a test box, and Start/Stop for the bot.

Opened by start.bat; runs at http://localhost:8501 on this computer only.
"""

import re
import subprocess
import sys
import time

import psutil
import streamlit as st

from config import (
    APP_DIR,
    DOCUMENTS_DIR,
    LOG_FILE,
    PID_FILE,
    PROVIDERS,
    STOP_FILE,
    list_documents,
    load_api_key,
    load_settings,
    save_api_key,
    save_settings,
)

st.set_page_config(page_title="Your WhatsApp Agent", page_icon="🤖", layout="centered")


# ---------- bot process helpers ----------

def bot_process():
    """The running bot's process, or None."""
    if not PID_FILE.exists():
        return None
    try:
        proc = psutil.Process(int(PID_FILE.read_text().strip()))
        if proc.is_running() and "main.py" in " ".join(proc.cmdline()):
            return proc
    except (ValueError, psutil.Error):
        pass
    PID_FILE.unlink(missing_ok=True)  # stale file from a crash
    return None


def start_bot():
    LOG_FILE.write_text("", encoding="utf-8")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=APP_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )
    for _ in range(20):  # wait until it has written its pid
        if bot_process():
            return
        time.sleep(0.5)


def stop_bot():
    proc = bot_process()
    if not proc:
        return
    STOP_FILE.touch()  # ask it to finish the current round and close Chrome
    try:
        proc.wait(timeout=30)
    except psutil.TimeoutExpired:
        for child in proc.children(recursive=True):
            child.kill()
        proc.kill()
    PID_FILE.unlink(missing_ok=True)
    STOP_FILE.unlink(missing_ok=True)


def whatsapp_to_markdown(text):
    """Show an answer here as it will look in WhatsApp (*bold* -> **bold**)."""
    return re.sub(r"(?<![*\w])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![*\w])", r"**\1**", text)


# ---------- page ----------

settings = load_settings()

st.title("🤖 Your WhatsApp Agent")
st.caption("Answers WhatsApp questions from your own PDF documents.")

st.warning(
    "**Use a separate WhatsApp number.** This tool automates WhatsApp Web, which "
    "WhatsApp does not officially allow, so the number could be banned. "
    "Don't use your personal number.",
    icon="⚠️",
)

running = bot_process() is not None

# Settings live in a form: every field is sent when Save is clicked. Outside a
# form, a pasted key is only registered after pressing Enter, so clicking Save
# straight after pasting would silently drop it.
with st.form("settings"):
    # 1. Business
    st.header("1. Your business")
    business_name = st.text_input(
        "Business name",
        settings["business_name"],
        placeholder="e.g. Sharma Insurance",
        help="The bot replies as this business's assistant.",
    )

    # 2. AI provider
    st.header("2. AI provider")
    provider_ids = list(PROVIDERS)
    provider = st.radio(
        "Which AI should answer?",
        provider_ids,
        index=provider_ids.index(settings["provider"]),
        format_func=lambda p: PROVIDERS[p]["label"],
        horizontal=True,
    )
    saved_key = load_api_key(settings["provider"])
    api_key = st.text_input(
        "API key",
        type="password",
        placeholder="Saved ✓ (leave empty to keep it)" if saved_key else "Paste your key here",
        help="Stored only on this computer, in the .env file.",
    )
    st.caption(
        " · ".join(f"[Get a {PROVIDERS[p]['label'].split(' (')[0]} key]({PROVIDERS[p]['key_url']})" for p in provider_ids)
    )

    with st.expander("Advanced"):
        chat_model = st.text_input(
            "Chat model",
            settings["chat_model"],
            help="Change this if the provider retires the default model. "
            "Empty = the provider's default.",
        )
        embedding_model = st.text_input("Embedding model", settings["embedding_model"])
        poll_seconds = st.number_input(
            "Check for new messages every (seconds)", 5, 300, int(settings["poll_seconds"])
        )
        multi_query = st.checkbox(
            "Search with reworded questions (better answers, more AI calls)",
            settings["multi_query"],
        )
        compression = st.checkbox(
            "Trim search results with AI (shorter context, more AI calls)",
            settings["compression"],
        )

    # 3. WhatsApp
    st.header("3. WhatsApp chat")
    chat_name = st.text_input(
        "Chat to answer in",
        settings["chat_name"],
        placeholder="Leave empty to use the chat at the top of the list",
        help="Exactly as the name appears in WhatsApp.",
    )

    submitted = st.form_submit_button("💾 Save settings", type="primary")

if submitted:
    if provider != settings["provider"]:
        # Switching provider: unchanged model names belong to the old provider,
        # so fall back to the new provider's defaults.
        if chat_model.strip() == settings["chat_model"]:
            chat_model = ""
        if embedding_model.strip() == settings["embedding_model"]:
            embedding_model = ""
    if api_key.strip():
        save_api_key(provider, api_key)
    save_settings(
        {
            "business_name": business_name.strip(),
            "provider": provider,
            "chat_model": chat_model.strip(),
            "embedding_model": embedding_model.strip(),
            "chat_name": chat_name.strip(),
            "poll_seconds": int(poll_seconds),
            "multi_query": multi_query,
            "compression": compression,
        }
    )
    settings = load_settings()
    if load_api_key(provider):
        st.success("Saved." + (" Restart the bot to use the new settings." if running else ""))
    else:
        st.warning(f"Saved, but there's no API key for {PROVIDERS[provider]['label']} yet. Paste it above and save again.")

# 4. Documents (outside the form: PDFs are saved as soon as they're added)
st.header("4. Your documents")
st.session_state.setdefault("upload_round", 0)
uploads = st.file_uploader(
    "Add PDFs",
    type="pdf",
    accept_multiple_files=True,
    key=f"uploads-{st.session_state.upload_round}",
)
if uploads:
    for upload in uploads:
        (DOCUMENTS_DIR / upload.name).write_bytes(upload.getvalue())
    # A fresh key empties the upload box, so a removed PDF isn't re-added.
    st.session_state.upload_round += 1
    st.rerun()

documents = list_documents()
if documents:
    for doc in documents:
        col_name, col_delete = st.columns([5, 1])
        col_name.write(f"📄 {doc.name}")
        if col_delete.button("Remove", key=f"rm-{doc.name}"):
            doc.unlink()
            st.rerun()
else:
    st.info("No PDFs yet. The bot answers only from the PDFs you add here.")

# 5. Test
st.header("5. Test before going live")
with st.form("test", clear_on_submit=False):
    question = st.text_input("Ask a question about your documents")
    asked = st.form_submit_button("Ask")
if asked and question.strip():
    if not load_api_key(settings["provider"]):
        st.error("Add and save your API key first.")
    elif not documents:
        st.error("Add at least one PDF first.")
    else:
        with st.spinner("Thinking... (the first question takes longer while your PDFs are indexed)"):
            try:
                from pdf_rag import answer_question

                st.success(whatsapp_to_markdown(answer_question(question.strip())))
            except Exception as error:
                st.error(f"Something went wrong: {error}")

# 6. Run
st.header("6. Run the bot")
ready = bool(load_api_key(settings["provider"])) and bool(documents)
if running:
    st.success("🟢 The bot is running. Keep this computer on.")
    if st.button("⏹ Stop bot"):
        with st.spinner("Stopping..."):
            stop_bot()
        st.rerun()
else:
    st.info("⚪ The bot is stopped.")
    if not ready:
        st.caption("Save your API key and add a PDF to enable Start.")
    if st.button("▶ Start bot", disabled=not ready, type="primary"):
        start_bot()
        st.rerun()
    st.caption(
        "Chrome opens WhatsApp Web. The first time, scan the QR code with your phone: "
        "WhatsApp → Settings → Linked devices → Link a device."
    )


@st.fragment(run_every=3)
def show_log():
    st.subheader("Activity")
    lines = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines() if LOG_FILE.exists() else []
    st.code("\n".join(lines[-30:]) or "Nothing yet.", language=None)


show_log()
