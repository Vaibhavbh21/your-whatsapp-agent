"""Selenium helpers for WhatsApp Web: open a chat, read its messages, send a reply.

Selectors use ids, ARIA roles and data-testid attributes instead of
auto-generated class names, which change with every WhatsApp Web release.
"""

import logging

from selenium import webdriver
from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import CHROME_PROFILE_DIR, load_settings

log = logging.getLogger(__name__)

# Long enough to scan the QR code on the first run.
LOGIN_TIMEOUT = 300
WAIT_TIMEOUT = 20

CHAT_LIST = (By.ID, "pane-side")
CHAT_ROWS = (By.CSS_SELECTOR, "#pane-side [role='listitem'], #pane-side [role='row']")
OPEN_CHAT = (By.ID, "main")
MESSAGE_ROWS = (By.CSS_SELECTOR, "#main [role='row']")
MESSAGE_BOX = (By.CSS_SELECTOR, "#main footer div[contenteditable='true']")

# Reads every message row in one browser call (fast, and no stale elements).
# Direction: the bubble's "tail-in"/"tail-out" marker when present (only the
# first bubble of a run has one), otherwise which side of the chat it sits on.
READ_MESSAGES_JS = r"""
const main = document.querySelector('#main');
if (!main) return [];
const mainRect = main.getBoundingClientRect();
const mainCenter = mainRect.left + mainRect.width / 2;
const out = [];
main.querySelectorAll("[role='row']").forEach((row, index) => {
  const bubble = row.querySelector("[data-testid='msg-container']");
  if (!bubble) return;  // system message (date divider, encryption notice...)
  const body = bubble.querySelector('[data-pre-plain-text] span.selectable-text')
            || bubble.querySelector('span.selectable-text');
  if (!body) return;    // media, sticker or deleted message: no text
  const text = body.innerText.trim();
  if (!text) return;

  let direction;
  if (row.querySelector("[data-testid='tail-in']")) direction = 'in';
  else if (row.querySelector("[data-testid='tail-out']")) direction = 'out';
  else {
    const r = bubble.getBoundingClientRect();
    direction = (r.left + r.width / 2) < mainCenter ? 'in' : 'out';
  }

  const idEl = row.querySelector('[data-id]');
  const id = idEl ? idEl.getAttribute('data-id') : `${index}:${direction}:${text}`;
  out.push({id, direction, text});
});
return out;
"""

driver_holder = {"driver": None}


def _is_alive(driver):
    try:
        driver.current_url
        return True
    except Exception:  # closed window, crashed browser or chromedriver gone
        return False


def get_driver():
    """Start Chrome once, open WhatsApp Web and wait until you are logged in.

    If the browser window was closed, a new one is started.
    """
    driver = driver_holder["driver"]
    if driver is not None:
        if _is_alive(driver):
            return driver
        log.warning("Browser was closed; starting a new one")
        try:
            driver.quit()
        except Exception:
            pass  # already gone
        driver_holder["driver"] = None

    options = Options()
    options.add_argument(f"--user-data-dir={CHROME_PROFILE_DIR}")

    driver = webdriver.Chrome(options=options)
    driver.get("https://web.whatsapp.com/")

    log.info("Opening WhatsApp Web. If a QR code shows, scan it with your phone: "
             "WhatsApp > Settings > Linked devices > Link a device")
    try:
        WebDriverWait(driver, LOGIN_TIMEOUT).until(
            EC.presence_of_element_located(CHAT_LIST)
        )
    except TimeoutException:
        driver.quit()
        raise RuntimeError(
            f"WhatsApp Web did not load within {LOGIN_TIMEOUT}s. Are you logged in?"
        )

    driver_holder["driver"] = driver
    return driver


def close_driver():
    driver = driver_holder["driver"]
    if driver is not None:
        try:
            driver.quit()
        except Exception:
            pass  # already closed
        driver_holder["driver"] = None


def _xpath_literal(text):
    """Quote a string for XPath, even if it contains both ' and "."""
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


def open_chat(attempts=3):
    """Open the configured chat, or the top chat if none is configured.

    The chat list redraws constantly, so an element can go stale between
    finding it and clicking it; retry a few times when that happens.
    """
    for attempt in range(1, attempts + 1):
        try:
            _open_chat_once()
            return
        except StaleElementReferenceException:
            if attempt == attempts:
                raise
            log.debug("Chat list redrew while opening the chat, retrying")


def _open_chat_once():
    driver = get_driver()
    wait = WebDriverWait(driver, WAIT_TIMEOUT)
    target_chat = load_settings()["chat_name"].strip()

    if target_chat:
        xpath = f"//div[@id='pane-side']//span[@title={_xpath_literal(target_chat)}]"
        try:
            chat = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        except TimeoutException:
            raise RuntimeError(
                f"Chat '{target_chat}' was not found in the chat list. "
                "Check the chat name on the setup screen."
            )
    else:
        wait.until(EC.presence_of_element_located(CHAT_ROWS))
        rows = driver.find_elements(*CHAT_ROWS)
        if not rows:
            raise RuntimeError("No chats found in WhatsApp.")
        # The list is virtualised: DOM order is not screen order, so pick the
        # row that is highest on screen.
        chat = min(rows, key=lambda row: row.location["y"])

    chat.click()
    wait.until(EC.presence_of_element_located(OPEN_CHAT))


def read_messages():
    """Return the open chat's messages, oldest first.

    Each message is a dict: {"id", "direction" ("in"/"out"), "text"}.
    Messages without text (images, stickers, deleted messages) are skipped.
    """
    driver = get_driver()
    open_chat()

    try:
        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located(MESSAGE_ROWS)
        )
    except TimeoutException:
        log.warning("No message rows found in the open chat")
        return []

    return driver.execute_script(READ_MESSAGES_JS) or []


def send_message(text):
    """Type text into the open chat and send it as one message."""
    driver = get_driver()
    box = WebDriverWait(driver, WAIT_TIMEOUT).until(
        EC.element_to_be_clickable(MESSAGE_BOX)
    )
    box.click()

    # A plain "\n" would press Enter and send each line as its own message,
    # so use Shift+Enter for line breaks and Enter only at the end.
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line:
            box.send_keys(line)
        if i < len(lines) - 1:
            box.send_keys(Keys.SHIFT, Keys.ENTER)
    box.send_keys(Keys.ENTER)
