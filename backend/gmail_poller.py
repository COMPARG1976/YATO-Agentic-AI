"""
gmail_poller.py — IMAP poller per inbox Gmail dell'hotel
Ogni POLL_INTERVAL secondi controlla le email non lette,
le processa con EmailAgent e invia la risposta via Gmail SMTP.
"""
import asyncio
import imaplib
import logging
import re
import smtplib
import threading
import time
from datetime import datetime
from email import message_from_bytes
from email.header import decode_header as _decode_header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

logger = logging.getLogger("gmail_poller")

GMAIL_IMAP_HOST = "imap.gmail.com"
GMAIL_IMAP_PORT = 993
GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 587
POLL_INTERVAL = 30  # secondi


# ──────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────
def _decode_str(raw: str) -> str:
    """Decodifica header RFC 2047 (es. =?utf-8?b?...?=)"""
    if not raw:
        return ""
    parts = _decode_header(raw)
    result = []
    for part, charset in parts:
        if isinstance(part, bytes):
            result.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            result.append(str(part))
    return "".join(result)


def _extract_addr(raw: str) -> str:
    """Estrae indirizzo email da 'Nome <email@dom>'"""
    match = re.search(r"<([^>]+)>", raw)
    return match.group(1).strip() if match else raw.strip()


def _get_text_body(msg) -> str:
    """Estrae la parte text/plain dal messaggio email"""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            disp = str(part.get("Content-Disposition", ""))
            if ct == "text/plain" and "attachment" not in disp:
                payload = part.get_payload(decode=True)
                if payload:
                    return payload.decode(
                        part.get_content_charset() or "utf-8", errors="replace"
                    ).strip()
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            return payload.decode(
                msg.get_content_charset() or "utf-8", errors="replace"
            ).strip()
    return ""


# ──────────────────────────────────────────────────────
# Invio risposta via Gmail SMTP
# ──────────────────────────────────────────────────────
def send_gmail_reply(
    gmail_user: str,
    app_password: str,
    to_addr: str,
    subject: str,
    body: str,
    in_reply_to: Optional[str] = None,
):
    """Invia una email di risposta usando Gmail SMTP (STARTTLS)"""
    msg = MIMEMultipart("alternative")
    msg["From"] = f"YATO Best Hotel <{gmail_user}>"
    msg["To"] = to_addr
    msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to

    msg.attach(MIMEText(body, "plain", "utf-8"))

    with smtplib.SMTP(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT, timeout=30) as server:
        server.ehlo()
        server.starttls()
        server.login(gmail_user, app_password)
        server.sendmail(gmail_user, to_addr, msg.as_string())

    logger.info(f"✅ Reply sent → {to_addr}")


# ──────────────────────────────────────────────────────
# GmailPoller
# ──────────────────────────────────────────────────────
class GmailPoller:
    """
    Lancia un thread in background che controlla la inbox Gmail ogni POLL_INTERVAL s.
    Quando trova email non lette:
      1. Le aggiunge all'EmailStore (notifica UI via WS)
      2. Chiama EmailAgent.process_email() per la risposta AI
      3. Se action=auto_reply → manda la risposta via Gmail SMTP
      4. Marca la email come letta su IMAP
    """

    def __init__(self, gmail_user: str, app_password: str, loop, EmailStore, EmailAgent):
        self.gmail_user = gmail_user
        self.app_password = app_password
        self.loop = loop
        self.EmailStore = EmailStore
        self.EmailAgent = EmailAgent
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self):
        self._running = True
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="GmailPoller"
        )
        self._thread.start()
        logger.info(
            f"📬 Gmail poller avviato — inbox: {self.gmail_user} (ogni {POLL_INTERVAL}s)"
        )

    def stop(self):
        self._running = False
        logger.info("Gmail poller fermato.")

    # ── loop principale ──────────────────────────────
    def _run(self):
        while self._running:
            try:
                self._check_inbox()
            except Exception as exc:
                logger.error(f"Errore poll Gmail: {exc}", exc_info=True)
            time.sleep(POLL_INTERVAL)

    # ── controlla inbox IMAP ─────────────────────────
    def _check_inbox(self):
        with imaplib.IMAP4_SSL(GMAIL_IMAP_HOST, GMAIL_IMAP_PORT) as imap:
            imap.login(self.gmail_user, self.app_password)
            imap.select("INBOX")

            _, data = imap.search(None, "UNSEEN")
            msg_ids = data[0].split()
            if not msg_ids:
                return

            logger.info(f"📧 {len(msg_ids)} nuova/e email trovata/e")

            for mid in msg_ids:
                try:
                    _, raw = imap.fetch(mid, "(RFC822)")
                    msg = message_from_bytes(raw[0][1])

                    from_raw  = _decode_str(msg.get("From", ""))
                    subject   = _decode_str(msg.get("Subject", "(nessun oggetto)"))
                    body      = _get_text_body(msg)
                    msg_id    = msg.get("Message-ID", "")
                    from_addr = _extract_addr(from_raw)

                    email_data = {
                        "id":               f"gmail_{int(datetime.now().timestamp() * 1000)}",
                        "from":             from_raw or from_addr,
                        "from_email":       from_addr,
                        "to":               [self.gmail_user],
                        "subject":          subject,
                        "body":             body,
                        "received_at":      datetime.now().isoformat(),
                        "status":           "pending",
                        "source":           "gmail",
                        "ai_reply":         None,
                        "escalation_reason": None,
                        "message_id":       msg_id,
                    }

                    # 1. Aggiungi a EmailStore (notifica WS)
                    self.EmailStore.add_email(email_data)

                    # 2. Processa con AI (in asyncio loop)
                    future = asyncio.run_coroutine_threadsafe(
                        self._process_and_reply(email_data), self.loop
                    )
                    future.result(timeout=90)

                    # 3. Marca come letta
                    imap.store(mid, "+FLAGS", "\\Seen")

                except Exception as exc:
                    logger.error(f"Errore email {mid}: {exc}", exc_info=True)

    # ── AI + reply ───────────────────────────────────
    async def _process_and_reply(self, email_data: dict):
        agent = self.EmailAgent()
        result = await agent.process_email(email_data)

        action      = result.get("action", "escalate")
        reply_text  = result.get("reply", "")
        reason      = result.get("reason", "")

        # Aggiorna store
        self.EmailStore.update_email(
            email_data["id"],
            {"status": action, "ai_reply": reply_text, "escalation_reason": reason},
        )

        # Notifica UI con email aggiornata
        updated = next(
            (e for e in self.EmailStore.get_emails() if e["id"] == email_data["id"]),
            email_data,
        )
        for listener in list(self.EmailStore._listeners):
            await listener(updated)

        # Invia risposta automatica se auto_reply
        if action == "auto_reply" and reply_text:
            to_addr = email_data.get("from_email", "")
            if to_addr:
                try:
                    send_gmail_reply(
                        gmail_user=self.gmail_user,
                        app_password=self.app_password,
                        to_addr=to_addr,
                        subject=email_data["subject"],
                        body=reply_text,
                        in_reply_to=email_data.get("message_id"),
                    )
                    self.EmailStore.update_email(email_data["id"], {"reply_sent": True})
                    logger.info(f"✅ Auto-reply inviata → {to_addr}")
                except Exception as exc:
                    logger.error(f"Errore invio reply: {exc}", exc_info=True)
                    self.EmailStore.update_email(
                        email_data["id"],
                        {"reply_sent": False, "reply_error": str(exc)},
                    )
