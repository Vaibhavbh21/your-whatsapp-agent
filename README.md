# 🤖 Your WhatsApp Agent

Your WhatsApp answers customer questions automatically, using **your own PDF documents**:
price lists, FAQs, brochures, policies.

- Runs on **your own Windows computer**. Your chats and documents never leave it.
- **Free** with a Google Gemini API key (free tier), or use OpenAI.
- Answers **only** from your documents. If the answer isn't there, it says so instead of guessing.
- Ignores greetings and chit-chat; replies only to questions.

> ⚠️ **Use a separate WhatsApp number.** This tool automates WhatsApp Web, which WhatsApp
> does not officially allow, so the number could be banned. Don't use your personal number.

---

## What you need

- A Windows 10 or 11 computer that stays on while the bot runs
- [Google Chrome](https://www.google.com/chrome/)
- [Python 3.10 or newer](https://www.python.org/downloads/). In the installer, **tick "Add python.exe to PATH"**
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey),
  or an [OpenAI API key](https://platform.openai.com/api-keys)
- A phone with WhatsApp for the number the bot will use

## Setup (about 10 minutes, once)

1. **Download** this project: green **Code** button → **Download ZIP**, then unzip it anywhere.
2. **Double-click `start.bat`.** The first time, it installs everything it needs
   (a few minutes). Then the setup screen opens in your browser.
3. **Fill in the setup screen:**
   1. Your business name
   2. Choose Gemini (free) or OpenAI, and paste your API key
   3. Optionally, the name of the chat to answer in (empty = the top chat)
   4. Click **Save settings**
   5. Upload your PDF(s)
4. **Test it:** type a question in *Test before going live* and check the answer.
5. Click **▶ Start bot.** Chrome opens WhatsApp Web. The first time, scan the QR code with
   your phone: *WhatsApp → Settings → Linked devices → Link a device*.

That's it. Customers message that WhatsApp number as usual, and the bot replies.
The *Activity* box shows each question and answer.

**Next time:** just double-click `start.bat` and click **Start bot**. Your settings and
WhatsApp login are remembered.

## How it works

```
New WhatsApp message
   → [WhatsApp agent]  Is the latest message a new question?  (greeting/chit-chat → skip)
   → [RAG agent]       Search your PDFs (meaning + keyword search) → write an answer
   → [Send agent]      Type the answer into WhatsApp and send it
```

Built with LangGraph, LangChain, FAISS + BM25 hybrid search, Selenium and Streamlit.

## FAQ

**Is it free?**
Yes. The software is free. With Gemini's free tier the AI costs nothing for normal use
(Google sets daily limits). OpenAI is pay-as-you-go.

**Is my data safe?**
Everything runs on your computer. Only the question and the matching parts of your PDF
are sent to the AI provider you chose, to write the answer.

**Does my computer need to stay on?**
Yes. The bot only replies while `start.bat` is running and the bot is started.

**It stopped working after a WhatsApp update.**
WhatsApp sometimes changes its web page. Download the latest version of this project and
copy your `documents` folder, `.env` and `settings.json` into it.

**The bot says the model is not found.**
Providers retire old models. On the setup screen, open **Advanced** and enter a current
model name from your provider's website.

**How do I stop it?**
Click **Stop bot**, or close the black `start.bat` window.

**How do I uninstall it?**
Delete the app folder, and the folder `%LOCALAPPDATA%\YourWhatsAppAgent`
(paste that into the File Explorer address bar). That second folder holds the
installed Python packages; it lives in a short path because Windows can't handle
very long file paths.

## Files

| File | What it does |
|---|---|
| `start.bat` | Installs everything (first time) and opens the setup screen |
| `app.py` | The setup screen |
| `main.py` | Runs the bot loop |
| `graph.py`, `agents_config.py`, `tools.py` | The three agents and how they connect |
| `pdf_rag.py` | Searches your PDFs and writes answers |
| `whatsapp_chat.py` | Reads and sends WhatsApp messages |
| `config.py`, `llm.py` | Settings and AI provider |

Your own files (`.env` with your API key, `settings.json`, `documents/`, `chrome-profile/`)
stay on your computer and are never uploaded.

## Disclaimer

This project is not affiliated with WhatsApp or Meta. It automates WhatsApp Web, which may
break WhatsApp's terms of service. Use it at your own risk, with a number you can afford to lose.
