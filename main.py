"""Run the WhatsApp bot: check the chat every few seconds and answer questions.

Usually started from the setup screen (app.py). It can also run on its own:
    python main.py          keep running (Ctrl+C to stop)
    python main.py --once   check once and exit
"""

import argparse
import logging
import os
import sys
import time

from config import LOG_FILE, PID_FILE, STOP_FILE, load_settings
from graph import graph
from whatsapp_chat import close_driver

log = logging.getLogger("bot")


def setup_logging():
    # Windows consoles can't print every character (emoji in answers);
    # replace those instead of crashing the log line.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )
    for noisy in ("httpx", "openai", "google_genai", "urllib3", "faiss", "selenium"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def run_once(last_message_id):
    state = {"question": "", "answer": "", "status": "START", "last_message_id": last_message_id}
    return graph.invoke(state)


def main():
    parser = argparse.ArgumentParser(description="WhatsApp PDF assistant")
    parser.add_argument("--once", action="store_true", help="check the chat once and exit")
    args = parser.parse_args()

    setup_logging()
    STOP_FILE.unlink(missing_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    log.info("Bot started. Waiting for questions...")

    last_message_id = None
    try:
        while not STOP_FILE.exists():
            try:
                result = run_once(last_message_id)
                last_message_id = result.get("last_message_id")
                if result["status"] == "SENT":
                    log.info("Reply sent")
            except Exception as error:
                # One bad round (page reload, network or API error) should
                # not stop the bot: log it and try again next round.
                log.error("This round failed: %s", error)
                log.debug("Details", exc_info=True)

            if args.once:
                break
            # Sleep in small steps so a stop request is noticed quickly.
            deadline = time.time() + load_settings()["poll_seconds"]
            while time.time() < deadline and not STOP_FILE.exists():
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        log.info("Bot stopped.")
        close_driver()
        PID_FILE.unlink(missing_ok=True)
        STOP_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
