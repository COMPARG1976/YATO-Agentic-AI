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
        with open(DATA_DIR / "bom.json", encoding="utf-8") as f:
            self.bom_data = json.load(f)
        with open(DATA_DIR / "ingredients.json", encoding="utf-8") as f:
            self.ingredients_data = json.load(f)
        with open(DATA_DIR / "kitchen_config.json", encoding="utf-8") as f:
            self.kitchen_config = json.load(f)

        # Quick-lookup dicts
        self._bom_by_dish = {entry["dish_id"]: entry for entry in self.bom_data["dishes"]}
        self._ing_by_id   = {ing["id"]: ing for ing in self.ingredients_data["ingredients"]}

    # ──────────────────────────────────────────────────
    # BOM cost helpers
    # ──────────────────────────────────────────────────
    def get_dish_cost(self, dish_id: str) -> dict:
        """Return pre-calculated BOM cost for a dish."""
        bom = self._bom_by_dish.get(dish_id)
        if not bom:
            return {"ingredient_cost": 0.0, "kitchen_cost": 0.0, "total_cost": 0.0, "prep_time_min": 0}
        return {
            "ingredient_cost": bom["ingredient_cost"],
            "kitchen_cost": bom["kitchen_cost"],
            "total_cost": bom["total_cost"],
            "prep_time_min": bom["prep_time_min"],
        }

    def _enrich_dish(self, dish: dict) -> dict:
        """Merge dish with BOM-calculated costs."""
        cost  = self.get_dish_cost(dish["id"])
        price = dish["price"]
        food_cost_pct = round(cost["total_cost"] / price * 100, 1) if price > 0 else 0.0
        margin_pct    = round(100 - food_cost_pct, 1)
        return {
            **dish,
            "ingredient_cost": cost["ingredient_cost"],
            "kitchen_cost":    cost["kitchen_cost"],
            "total_cost":      cost["total_cost"],
            "food_cost_pct":   food_cost_pct,
            "margin_pct":      margin_pct,
        }

    def get_bom_detail(self, dish_id: str) -> dict | None:
        """Return full BOM (ingredients list + costs) for a specific dish."""
        return self._bom_by_dish.get(dish_id)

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
                title   = item.get("title", "")
                snippet = item.get("snippet", "")
                link    = item.get("link", "")
                lines.append(f"**{title}**\n{snippet}\n{link}")
            return "\n\n".join(lines) if lines else "Nessun risultato trovato."
        except Exception as exc:
            logger.error(f"Serper error: {exc}")
            return f"Errore nella ricerca web: {exc}"

    # ──────────────────────────────────────────────────
    # Tool: get local data (menu + sales + BOM costs)
    # ──────────────────────────────────────────────────
    def _get_local_data(self) -> str:
        enriched_dishes = [self._enrich_dish(d) for d in self.menu_data["dishes"]]
        combined = {
            "menu": {**self.menu_data, "dishes": enriched_dishes},
            "sales_summary": self.sales_data["summary"],
            "pairings":      self.sales_data["pairings"],
            "totals":        self.sales_data["totals"],
            "kitchen_config": self.kitchen_config,
        }
        return json.dumps(combined, ensure_ascii=False)

    # ──────────────────────────────────────────────────
    # Tool: simulate new dish cost
    # ──────────────────────────────────────────────────
    def _calculate_new_dish_cost(self, ingredients_list: list, prep_time_min: int) -> str:
        """Estimate total cost for a new/hypothetical dish from ingredient list + prep time."""
        kpm        = self.kitchen_config["kitchen_cost_per_minute"]
        total_ing  = 0.0
        details    = []

        for item in ingredients_list:
            name      = item.get("name", "?")
            qty       = float(item.get("quantity", 0))
            unit      = item.get("unit", "kg")
            unit_cost = item.get("unit_cost")  # may be None

            # Try auto-match in ingredients DB if unit_cost not provided
            if unit_cost is None:
                for ing in self.ingredients_data["ingredients"]:
                    if (ing["name"].lower() in name.lower()
                            or name.lower() in ing["name"].lower()):
                        unit_cost = ing["cost_per_unit"]
                        break

            if unit_cost is not None:
                line_cost  = round(qty * float(unit_cost), 2)
                total_ing += line_cost
                details.append({
                    "ingrediente":   name,
                    "quantità":      qty,
                    "unità":         unit,
                    "costo_unitario": unit_cost,
                    "costo_riga":    line_cost,
                })
            else:
                details.append({
                    "ingrediente":   name,
                    "quantità":      qty,
                    "unità":         unit,
                    "costo_unitario": "non trovato",
                    "costo_riga":    0,
                    "nota":          "Inserire prezzo manuale",
                })

        kitchen_cost = round(prep_time_min * kpm, 2)
        total_cost   = round(total_ing + kitchen_cost, 2)

        return json.dumps({
            "dettaglio_ingredienti": details,
            "riepilogo": {
                "costo_ingredienti":             round(total_ing, 2),
                "costo_cucina":                  kitchen_cost,
                "costo_totale_piatto":           total_cost,
                "prep_time_min":                 prep_time_min,
                "kitchen_cost_per_min":          kpm,
                "prezzi_suggeriti_per_target_fc": {
                    "target_30pct": round(total_cost / 0.30, 2),
                    "target_35pct": round(total_cost / 0.35, 2),
                    "target_40pct": round(total_cost / 0.40, 2),
                },
            },
        }, ensure_ascii=False, indent=2)

    # ──────────────────────────────────────────────────
    # Dashboard (no AI call)
    # ──────────────────────────────────────────────────
    async def get_dashboard_data(self) -> dict:
        dishes    = self.menu_data["dishes"]
        summary   = self.sales_data["summary"]
        target_fc = self.menu_data["target_food_cost_pct"]

        enriched      = []
        total_revenue = 0.0
        total_fc      = 0.0

        for dish in dishes:
            did   = dish["id"]
            cost  = self.get_dish_cost(did)
            price = dish["price"]

            food_cost_pct = round(cost["total_cost"] / price * 100, 1) if price > 0 else 0.0
            margin_pct    = round(100 - food_cost_pct, 1)

            s              = summary.get(did, {})
            qty            = s.get("qty_90d", 0)
            revenue        = s.get("revenue_90d", 0.0)
            fc_total       = round(cost["total_cost"] * qty, 2)
            margin_total   = round(revenue - fc_total, 2)

            total_revenue += revenue
            total_fc      += fc_total

            # Include BOM ingredient list for frontend expandable rows
            bom = self._bom_by_dish.get(did, {})

            enriched.append({
                **dish,
                # BOM costs
                "ingredient_cost":   cost["ingredient_cost"],
                "kitchen_cost":      cost["kitchen_cost"],
                "total_cost":        cost["total_cost"],
                "food_cost_pct":     food_cost_pct,
                "margin_pct":        margin_pct,
                # Sales
                "qty_90d":           qty,
                "revenue_90d":       revenue,
                "food_cost_total_90d": fc_total,
                "margin_total_90d":  margin_total,
                "trend":             s.get("trend", "stable"),
                "trend_pct":         s.get("trend_pct", 0.0),
                "avg_actual_prep_min": s.get("avg_actual_prep_min",
                                             dish.get("avg_prep_time_min", 0)),
                "flag": ("danger"  if food_cost_pct > 40
                         else "warning" if food_cost_pct > target_fc
                         else "ok"),
                # BOM ingredient breakdown (for frontend table expansion)
                "bom_ingredients": bom.get("ingredients", []),
                "bom_prep_time_min": bom.get("prep_time_min", dish.get("avg_prep_time_min", 0)),
            })

        avg_margin       = round(100 - (total_fc / total_revenue * 100), 1) if total_revenue > 0 else 0
        best_seller_id   = max(summary, key=lambda k: summary[k]["qty_90d"])
        worst_margin     = min(enriched, key=lambda d: d["margin_pct"])
        dishes_under_tgt = [d for d in enriched if d["food_cost_pct"] > target_fc]

        categories: dict = {}
        for d in enriched:
            cat = d["category"]
            categories.setdefault(cat, {"revenue": 0, "qty": 0, "count": 0})
            categories[cat]["revenue"] += d["revenue_90d"]
            categories[cat]["qty"]     += d["qty_90d"]
            categories[cat]["count"]   += 1

        return {
            "kpis": {
                "total_revenue_90d":    round(total_revenue, 2),
                "avg_margin_pct":       avg_margin,
                "best_seller":          summary[best_seller_id]["name"],
                "best_seller_qty":      summary[best_seller_id]["qty_90d"],
                "worst_margin_dish":    worst_margin["name"],
                "worst_margin_pct":     worst_margin["margin_pct"],
                "dishes_under_target":  len(dishes_under_tgt),
                "target_food_cost_pct": target_fc,
            },
            "dishes":     sorted(enriched, key=lambda d: d["revenue_90d"], reverse=True),
            "categories": categories,
            "pairings":   self.sales_data["pairings"][:8],
            "monthly":    self.sales_data["monthly_breakdown"],
        }

    # ──────────────────────────────────────────────────
    # Full AI analysis
    # ──────────────────────────────────────────────────
    async def analyze_menu(self) -> dict:
        enriched_dishes = [self._enrich_dish(d) for d in self.menu_data["dishes"]]
        enriched_menu   = {**self.menu_data, "dishes": enriched_dishes}
        dishes_json     = json.dumps(enriched_menu, ensure_ascii=False)
        sales_json      = json.dumps(
            {"summary": self.sales_data["summary"], "pairings": self.sales_data["pairings"]},
            ensure_ascii=False,
        )

        prompt = f"""Sei un consulente esperto di revenue management e food strategy per ristoranti italiani di lusso.

Analizza i seguenti dati del Ristorante YATO a Milano e produci raccomandazioni concrete in JSON.

MENU (food cost calcolati da BOM reale — costo ingredienti + costo cucina a €{self.kitchen_config['kitchen_cost_per_minute']}/min):
{dishes_json}

DATI VENDITE (90 giorni):
{sales_json}

Target food cost: {self.menu_data['target_food_cost_pct']}%
Nota: i food cost derivano da una BOM reale, non da stime. Tienilo in considerazione nelle raccomandazioni.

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
                        "Recupera i dati interni del ristorante: menu completo con food cost da BOM reale "
                        "(costo ingredienti + costo cucina), vendite ultimi 90 giorni, margini, abbinamenti."
                    ),
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "calculate_new_dish_cost",
                    "description": (
                        "Calcola il costo stimato di un nuovo piatto ipotetico in base agli ingredienti e al "
                        "tempo di preparazione. Usa quando il cuoco o il management vuole simulare il costo di "
                        "un nuovo piatto prima di inserirlo in carta, verificare la marginalità, o confrontare "
                        "varianti di ricetta con ingredienti diversi."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "ingredients": {
                                "type": "array",
                                "description": "Lista degli ingredienti del piatto",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "name":      {"type": "string",  "description": "Nome dell'ingrediente"},
                                        "quantity":  {"type": "number",  "description": "Quantità"},
                                        "unit":      {"type": "string",  "description": "Unità di misura (kg, L, pz, g)"},
                                        "unit_cost": {"type": "number",  "description": "Costo per unità in € (opzionale — se omesso cerca nel DB)"},
                                    },
                                    "required": ["name", "quantity", "unit"],
                                },
                            },
                            "prep_time_min": {
                                "type": "integer",
                                "description": "Tempo di preparazione del piatto in minuti",
                            },
                        },
                        "required": ["ingredients", "prep_time_min"],
                    },
                },
            },
        ]

        system_prompt = """Sei un consulente senior di revenue management e food strategy per il Ristorante YATO, cucina italiana di qualità a Milano (hotel 4 stelle).

Il tuo obiettivo è aiutare il management a:
• Ottimizzare il menu (prezzi, margini, composizione)
• Analizzare le performance dei piatti
• Individuare opportunità di revenue
• Confrontarsi con trend e competitor del settore
• Simulare il costo di nuovi piatti prima di inserirli in carta

Hai accesso a:
1. Dati interni con food cost da BOM reale (usa get_local_data quando necessario)
2. Ricerca web in tempo reale (usa search_web per info su Gambero Rosso, trend, competitor)
3. Calcolatore costo nuovo piatto (usa calculate_new_dish_cost per simulazioni cucina)

Regole:
• Rispondi sempre in italiano
• Sii specifico e basato sui dati
• Quando citi fonti esterne, indicale
• Quando usi dati interni, cita numeri concreti (€ e %)
• Tono: consulente esperto, diretto, propositivo"""

        messages = [{"role": "system", "content": system_prompt}]
        for msg in history[-12:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": message})

        # First LLM call — tool selection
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

                elif fn_name == "calculate_new_dish_cost":
                    yield "\n🧮 *Calcolo BOM nuovo piatto...*\n\n"
                    result = self._calculate_new_dish_cost(
                        fn_args.get("ingredients", []),
                        fn_args.get("prep_time_min", 10),
                    )

                else:
                    result = "Strumento non disponibile."

                messages.append({
                    "role":         "tool",
                    "tool_call_id": tool_call.id,
                    "content":      result,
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
