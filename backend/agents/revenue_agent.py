import json
import os
import logging
import httpx
from pathlib import Path
from openai import AsyncOpenAI
from typing import AsyncGenerator

logger = logging.getLogger("revenue_agent")

DATA_DIR = Path(__file__).parent.parent / "data"


class RevenueAgent:
    def __init__(self):
        self.client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.serper_key = os.getenv("SERPER_API_KEY", "")

        with open(DATA_DIR / "menu.json", encoding="utf-8") as f:
            self.menu_data = json.load(f)
        with open(DATA_DIR / "sales.json", encoding="utf-8") as f:
            self.sales_data = json.load(f)

    # ──────────────────────────────────────────────────
    # Tool: web search via Serper
    # ──────────────────────────────────────────────────
    async def _search_web(self, query: str) -> str:
        if not self.serper_key:
            return "Ricerca web non disponibile (SERPER_API_KEY mancante)."
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    "https://google.serper.dev/search",
                    headers={
                        "X-API-KEY": self.serper_key,
                        "Content-Type": "application/json",
                    },
                    json={"q": query, "gl": "it", "hl": "it", "num": 6},
                )
                data = resp.json()
            lines = []
            for item in data.get("organic", [])[:6]:
                title = item.get("title", "")
                snippet = item.get("snippet", "")
                link = item.get("link", "")
                lines.append(f"**{title}**\n{snippet}\n{link}")
            return "\n\n".join(lines) if lines else "Nessun risultato trovato."
        except Exception as exc:
            logger.error(f"Serper error: {exc}")
            return f"Errore nella ricerca web: {exc}"

    # ──────────────────────────────────────────────────
    # Tool: get local menu + sales data
    # ──────────────────────────────────────────────────
    def _get_local_data(self) -> str:
        combined = {
            "menu": self.menu_data,
            "sales_summary": self.sales_data["summary"],
            "pairings": self.sales_data["pairings"],
            "totals": self.sales_data["totals"],
        }
        return json.dumps(combined, ensure_ascii=False)

    # ──────────────────────────────────────────────────
    # Dashboard data (no AI call needed)
    # ──────────────────────────────────────────────────
    async def get_dashboard_data(self) -> dict:
        dishes = self.menu_data["dishes"]
        summary = self.sales_data["summary"]
        target_fc = self.menu_data["target_food_cost_pct"]

        # KPIs
        total_revenue = sum(v["revenue_90d"] for v in summary.values())
        total_fc = sum(v["food_cost_total"] for v in summary.values())
        avg_margin = round(100 - (total_fc / total_revenue * 100), 1)
        best_seller_id = max(summary, key=lambda k: summary[k]["qty_90d"])
        worst_margin_dish = min(dishes, key=lambda d: d["margin_pct"])
        dishes_under_target = [d for d in dishes if d["food_cost_pct"] > target_fc]

        # Build enriched dish list (merge menu + sales)
        enriched = []
        for dish in dishes:
            did = dish["id"]
            s = summary.get(did, {})
            enriched.append({
                **dish,
                "qty_90d": s.get("qty_90d", 0),
                "revenue_90d": s.get("revenue_90d", 0.0),
                "margin_total_90d": s.get("margin_total", 0.0),
                "trend": s.get("trend", "stable"),
                "trend_pct": s.get("trend_pct", 0.0),
                "avg_actual_prep_min": s.get("avg_actual_prep_min", dish["avg_prep_time_min"]),
                "flag": "danger" if dish["food_cost_pct"] > 40
                        else "warning" if dish["food_cost_pct"] > target_fc
                        else "ok",
            })

        # Category revenue breakdown
        categories = {}
        for d in enriched:
            cat = d["category"]
            categories.setdefault(cat, {"revenue": 0, "qty": 0, "count": 0})
            categories[cat]["revenue"] += d["revenue_90d"]
            categories[cat]["qty"] += d["qty_90d"]
            categories[cat]["count"] += 1

        return {
            "kpis": {
                "total_revenue_90d": round(total_revenue, 2),
                "avg_margin_pct": avg_margin,
                "best_seller": summary[best_seller_id]["name"],
                "best_seller_qty": summary[best_seller_id]["qty_90d"],
                "worst_margin_dish": worst_margin_dish["name"],
                "worst_margin_pct": worst_margin_dish["margin_pct"],
                "dishes_under_target": len(dishes_under_target),
                "target_food_cost_pct": target_fc,
            },
            "dishes": sorted(enriched, key=lambda d: d["revenue_90d"], reverse=True),
            "categories": categories,
            "pairings": self.sales_data["pairings"][:8],
            "monthly": self.sales_data["monthly_breakdown"],
        }

    # ──────────────────────────────────────────────────
    # Full AI analysis
    # ──────────────────────────────────────────────────
    async def analyze_menu(self) -> dict:
        dishes_json = json.dumps(self.menu_data, ensure_ascii=False)
        sales_json = json.dumps(
            {"summary": self.sales_data["summary"], "pairings": self.sales_data["pairings"]},
            ensure_ascii=False,
        )

        prompt = f"""Sei un consulente esperto di revenue management e food strategy per ristoranti italiani di lusso.

Analizza i seguenti dati del Ristorante YATO a Milano e produci raccomandazioni concrete in JSON.

MENU (con food cost e margini):
{dishes_json}

DATI VENDITE (90 giorni):
{sales_json}

Target food cost: {self.menu_data['target_food_cost_pct']}%

Produci un JSON con questa struttura:
{{
  "spingere": [
    {{"id": "...", "nome": "...", "motivo": "...", "azione_suggerita": "..."}}
  ],
  "rimuovere": [
    {{"id": "...", "nome": "...", "motivo": "...", "alternativa_suggerita": "..."}}
  ],
  "aggiustare_prezzo": [
    {{"id": "...", "nome": "...", "prezzo_attuale": 0, "prezzo_suggerito": 0, "motivo": "..."}}
  ],
  "sotto_marginalita": [
    {{"id": "...", "nome": "...", "food_cost_pct_attuale": 0, "food_cost_pct_target": 30, "intervento": "..."}}
  ],
  "insight_generale": "..."
}}"""

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "Sei un consulente di revenue management per ristoranti. Rispondi sempre in italiano."},
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
                max_tokens=2000,
            )
            return json.loads(response.choices[0].message.content)
        except Exception as exc:
            logger.error(f"analyze_menu error: {exc}", exc_info=True)
            return {"error": str(exc)}

    # ──────────────────────────────────────────────────
    # Streaming chat with tool calling
    # ──────────────────────────────────────────────────
    async def chat_stream(self, message: str, history: list) -> AsyncGenerator[str, None]:
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "search_web",
                    "description": (
                        "Cerca informazioni esterne: tendenze culinarie italiane, recensioni su "
                        "Gambero Rosso, Identità Golose, prezzi competitor a Milano, nuovi ingredienti, "
                        "tecniche di cucina, abbinamenti vino-cibo, valutazioni ristoranti."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Query di ricerca ottimizzata per trovare informazioni culinarie italiane",
                            }
                        },
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_local_data",
                    "description": (
                        "Recupera i dati interni del ristorante: menu completo con prezzi e food cost, "
                        "vendite degli ultimi 90 giorni, margini, abbinamenti piatti frequenti."
                    ),
                    "parameters": {"type": "object", "properties": {}},
                },
            },
        ]

        system_prompt = """Sei un consulente senior di revenue management e food strategy per il Ristorante YATO, cucina italiana di qualità a Milano (hotel 4 stelle).

Il tuo obiettivo è aiutare il management a:
• Ottimizzare il menu (prezzi, margini, composizione)
• Analizzare le performance dei piatti
• Individuare opportunità di revenue
• Confrontarsi con trend e competitor del settore

Hai accesso a:
1. Dati interni del ristorante (usa get_local_data quando necessario)
2. Ricerca web in tempo reale (usa search_web per info su Gambero Rosso, trend, competitor)

Regole:
• Rispondi sempre in italiano
• Sii specifico e basato sui dati
• Quando citi fonti esterne, indicale
• Quando usi dati interni, cita numeri concreti
• Tono: consulente esperto, diretto, propositivo"""

        messages = [{"role": "system", "content": system_prompt}]
        for msg in history[-12:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": message})

        # First LLM call (tool selection)
        response = await self.client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.3,
        )

        assistant_msg = response.choices[0].message

        if assistant_msg.tool_calls:
            messages.append(assistant_msg)

            for tool_call in assistant_msg.tool_calls:
                fn_name = tool_call.function.name
                fn_args = json.loads(tool_call.function.arguments or "{}")

                if fn_name == "search_web":
                    query = fn_args.get("query", "")
                    yield f"\n🔍 *Ricerca in corso:* _{query}_\n\n"
                    result = await self._search_web(query)
                elif fn_name == "get_local_data":
                    yield "\n📊 *Caricamento dati ristorante...*\n\n"
                    result = self._get_local_data()
                else:
                    result = "Strumento non disponibile."

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                })

        # Final streaming response
        stream = await self.client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            stream=True,
            temperature=0.3,
            max_tokens=1500,
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                yield delta.content
