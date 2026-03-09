import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

load_dotenv()

from smtp_server import EmailStore
from agents.email_agent import EmailAgent, MOCK_EMAILS
from agents.revenue_agent import RevenueAgent
from gmail_poller import GmailPoller

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("main")

# ──────────────────────────────────────────────────────
# WebSocket connection manager
# ──────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.connections: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.append(ws)
        logger.info(f"WS connected. Total: {len(self.connections)}")

    def disconnect(self, ws: WebSocket):
        if ws in self.connections:
            self.connections.remove(ws)
        logger.info(f"WS disconnected. Total: {len(self.connections)}")

    async def broadcast(self, payload: dict):
        dead = []
        for ws in self.connections:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = ConnectionManager()
email_agent = EmailAgent()
revenue_agent = RevenueAgent()


# ──────────────────────────────────────────────────────
# Lifespan: load mock emails + start Gmail poller
# ──────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    EmailStore.set_loop(loop)

    # Pre-load mock emails
    for email in MOCK_EMAILS:
        EmailStore._emails.append(dict(email))

    # Register WebSocket notifier
    async def notify(email_data: dict):
        await ws_manager.broadcast({"type": "new_email", "data": email_data})

    EmailStore.add_listener(notify)

    # Start Gmail poller (attivo solo se GMAIL_USER + GMAIL_APP_PASSWORD sono settati)
    gmail_poller = None
    gmail_user = os.getenv("GMAIL_USER", "").strip()
    gmail_pwd  = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    if gmail_user and gmail_pwd:
        gmail_poller = GmailPoller(
            gmail_user=gmail_user,
            app_password=gmail_pwd,
            loop=loop,
            EmailStore=EmailStore,
            EmailAgent=EmailAgent,
        )
        gmail_poller.start()
    else:
        logger.info("Gmail poller disabilitato (GMAIL_USER / GMAIL_APP_PASSWORD non configurati).")

    logger.info("YATO Agentic AI backend ready.")

    yield

    if gmail_poller:
        gmail_poller.stop()
    logger.info("Backend fermato.")


# ──────────────────────────────────────────────────────
# App
# ──────────────────────────────────────────────────────
app = FastAPI(title="YATO Agentic AI API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────────────
# Models
# ──────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    history: list = []


# ──────────────────────────────────────────────────────
# Health
# ──────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    gmail_user = os.getenv("GMAIL_USER", "").strip()
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "serper_configured": bool(os.getenv("SERPER_API_KEY")),
        "gmail_configured": bool(gmail_user and os.getenv("GMAIL_APP_PASSWORD")),
        "gmail_user": gmail_user if gmail_user else None,
    }


# ──────────────────────────────────────────────────────
# Email Agent routes
# ──────────────────────────────────────────────────────
@app.get("/api/emails")
async def get_emails():
    return {"emails": EmailStore.get_emails()}


@app.post("/api/emails/{email_id}/reply")
async def generate_reply(email_id: str):
    emails = EmailStore.get_emails()
    email_data = next((e for e in emails if e["id"] == email_id), None)
    if not email_data:
        return {"error": "Email non trovata"}

    result = await email_agent.process_email(email_data)

    # Persist result
    EmailStore.update_email(email_id, {
        "status": result.get("action", "escalate"),
        "ai_reply": result.get("reply", ""),
        "escalation_reason": result.get("reason"),
    })

    # Notify websocket clients
    updated = next((e for e in EmailStore.get_emails() if e["id"] == email_id), None)
    if updated:
        await ws_manager.broadcast({"type": "email_updated", "data": updated})

    return result


@app.delete("/api/emails/{email_id}")
async def delete_email(email_id: str):
    EmailStore._emails = [e for e in EmailStore._emails if e["id"] != email_id]
    return {"ok": True}


# ──────────────────────────────────────────────────────
# Revenue Agent routes
# ──────────────────────────────────────────────────────
@app.get("/api/revenue/dashboard")
async def get_dashboard():
    return await revenue_agent.get_dashboard_data()


@app.post("/api/revenue/analyze")
async def analyze_menu():
    return await revenue_agent.analyze_menu()


@app.get("/api/revenue/ingredients")
async def get_ingredients():
    return {"ingredients": revenue_agent.ingredients_data["ingredients"]}


@app.get("/api/revenue/bom/{dish_id}")
async def get_bom(dish_id: str):
    bom = revenue_agent.get_bom_detail(dish_id)
    if not bom:
        return {"error": f"BOM non trovata per il piatto {dish_id}"}
    return bom


@app.post("/api/revenue/chat")
async def chat_stream(req: ChatRequest):
    async def event_generator():
        try:
            async for chunk in revenue_agent.chat_stream(req.message, req.history):
                payload = json.dumps({"chunk": chunk}, ensure_ascii=False)
                yield f"data: {payload}\n\n"
        except Exception as exc:
            logger.error(f"Chat stream error: {exc}", exc_info=True)
            err_payload = json.dumps({"chunk": "\n\n⚠️ Errore: " + str(exc), "error": True})
            yield f"data: {err_payload}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ──────────────────────────────────────────────────────
# WebSocket for real-time email notifications
# ──────────────────────────────────────────────────────
@app.websocket("/ws/emails")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive ping
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
