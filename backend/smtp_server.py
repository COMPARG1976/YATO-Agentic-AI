import asyncio
import logging
from typing import List, Callable, Any
from datetime import datetime

logger = logging.getLogger("email_store")


# ──────────────────────────────────────────────────────
# In-memory store for received emails
# ──────────────────────────────────────────────────────
class EmailStore:
    _emails: List[dict] = []
    _listeners: List[Callable] = []
    _loop: Any = None

    @classmethod
    def set_loop(cls, loop):
        cls._loop = loop

    @classmethod
    def add_email(cls, email_data: dict):
        cls._emails.append(email_data)
        logger.info(f"Email stored: '{email_data['subject']}' from {email_data['from']}")
        for listener in list(cls._listeners):
            if cls._loop and cls._loop.is_running():
                asyncio.run_coroutine_threadsafe(listener(email_data), cls._loop)

    @classmethod
    def get_emails(cls) -> List[dict]:
        return list(cls._emails)

    @classmethod
    def add_listener(cls, listener: Callable):
        cls._listeners.append(listener)

    @classmethod
    def remove_listener(cls, listener: Callable):
        if listener in cls._listeners:
            cls._listeners.remove(listener)

    @classmethod
    def update_email(cls, email_id: str, updates: dict):
        for email in cls._emails:
            if email["id"] == email_id:
                email.update(updates)
                return True
        return False
