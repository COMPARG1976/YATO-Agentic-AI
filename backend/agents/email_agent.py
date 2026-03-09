import json
import os
import logging
from pathlib import Path
from openai import AsyncOpenAI

logger = logging.getLogger("email_agent")

DATA_DIR = Path(__file__).parent.parent / "data"

MOCK_EMAILS = [

    # ══════════════════════════════════════════════════
    # AUTO-REPLY — 5 email già processate e risposte
    # ══════════════════════════════════════════════════
    {
        "id": "mock_a1",
        "from": "giovanni.rossi@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Orari check-in",
        "body": "Buongiorno, arrivo giovedì prossimo con un volo che atterra alle 11:00, quindi arriverei circa alle 12:30. È possibile fare il check-in anticipato? Grazie mille.",
        "received_at": "2024-12-28T09:14:00",
        "status": "auto_reply",
        "source": "mock",
        "ai_reply": (
            "Gentile Signor Rossi,\n\n"
            "Grazie per averci contattato!\n\n"
            "Il check-in standard è disponibile dalle ore 14:00. Per il suo arrivo previsto alle 12:30 "
            "offriamo il servizio di Early Check-in dalle ore 10:00 al costo di €35, "
            "soggetto a disponibilità della camera.\n\n"
            "Le consigliamo di confermarci il giorno precedente l'arrivo per garantire la camera pronta.\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": None,
    },
    {
        "id": "mock_a2",
        "from": "m.bianchi@outlook.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Parcheggio auto elettrica",
        "body": "Salve, prenoto per il weekend del 10-12 gennaio. Arriverò con la mia Tesla e vorrei sapere se avete colonnine di ricarica e qual è il costo del parcheggio.",
        "received_at": "2024-12-28T10:32:00",
        "status": "auto_reply",
        "source": "mock",
        "ai_reply": (
            "Gentile Signor Bianchi,\n\n"
            "Siamo lieti di confermarle che il nostro hotel dispone di un parcheggio privato coperto "
            "con colonnine di ricarica per veicoli elettrici incluse.\n\n"
            "• Costo parcheggio: €22 per notte, ricarica EV inclusa\n"
            "• Prenotazione consigliata per garantire il posto con colonnina\n\n"
            "La preghiamo di segnalare la necessità della colonnina al momento della prenotazione.\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": None,
    },
    {
        "id": "mock_a3",
        "from": "sarah.johnson@yahoo.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Shellfish allergy – Restaurant menu",
        "body": "Hello, I have a reservation for next Friday. I have a severe shellfish allergy and my husband is lactose intolerant. Which dishes can we safely eat at your restaurant? Thank you.",
        "received_at": "2024-12-28T11:05:00",
        "status": "auto_reply",
        "source": "mock",
        "ai_reply": (
            "Dear Ms. Johnson,\n\n"
            "Thank you for informing us — your safety is our absolute priority.\n\n"
            "SHELLFISH-FREE dishes: Tagliatelle al Ragù Bolognese, Risotto ai Funghi Porcini, "
            "Tagliata di Manzo, Ossobuco alla Milanese, Bistecca alla Fiorentina, "
            "Bruschetta al Pomodoro, and all desserts (Tiramisù, Panna Cotta, Cannoli Siciliani).\n"
            "Please AVOID: Spaghetti alle Vongole, Antipasto Misto di Mare (shellfish).\n\n"
            "LACTOSE-FREE options: all meat and fish dishes, Bruschetta, Minestrone della Tradizione. "
            "Please note Tiramisù and Panna Cotta contain dairy.\n\n"
            "We recommend notifying your waiter so the chef can take extra precautions.\n\n"
            "Kind regards,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": None,
    },
    {
        "id": "mock_a4",
        "from": "luca.ferrari@libero.it",
        "to": ["info@yatobesthotel.it"],
        "subject": "Policy cancellazione prenotazione",
        "body": "Gentili, ho prenotato una camera Superior per il 15 gennaio con tariffa standard. Purtroppo ho avuto un imprevisto e devo capire se posso cancellare senza penali.",
        "received_at": "2024-12-28T14:20:00",
        "status": "auto_reply",
        "source": "mock",
        "ai_reply": (
            "Gentile Signor Ferrari,\n\n"
            "Grazie per averci contattato.\n\n"
            "La nostra policy di cancellazione prevede:\n"
            "• Cancellazione gratuita entro 48 ore prima dell'arrivo\n"
            "• Cancellazione tardiva o no-show: addebito di 1 notte\n\n"
            "Per la sua prenotazione del 15 gennaio, la cancellazione gratuita è possibile "
            "entro il 13 gennaio.\n\n"
            "Per procedere, può rispondere a questa email con il suo numero di prenotazione "
            "oppure contattare la reception.\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": None,
    },
    {
        "id": "mock_a5",
        "from": "p.marini@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Orari colazione e WiFi",
        "body": "Salve, sono ospite dal 5 al 7 gennaio. Potreste dirmi gli orari della colazione? E il WiFi è gratuito?",
        "received_at": "2024-12-27T16:45:00",
        "status": "auto_reply",
        "source": "mock",
        "ai_reply": (
            "Gentile Signor Marini,\n\n"
            "Siamo lieti di fornirle le informazioni richieste.\n\n"
            "Colazione:\n"
            "• Orario: 07:00 – 10:30\n"
            "• Disponibile nel ristorante al piano terra\n\n"
            "WiFi:\n"
            "• Gratuito in tutte le aree dell'hotel, camere incluse\n"
            "• Credenziali fornite al momento del check-in\n\n"
            "La attendiamo con piacere dal 5 gennaio!\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": None,
    },

    # ══════════════════════════════════════════════════
    # ESCALATION — 5 email con bozza risposta + [PLACEHOLDER]
    # ══════════════════════════════════════════════════
    {
        "id": "mock_e1",
        "from": "angry.guest@hotmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "RECLAMO URGENTE – Rumori notturni inaccettabili",
        "body": "Sono estremamente deluso. Stanotte ho dormito pochissimo a causa di rumori del cantiere fino alle 2 di notte. Nessuno mi aveva avvisato. Chiedo un rimborso parziale per il disagio e voglio essere contattato dal responsabile entro oggi. Prenotazione #YAT-2024-4489.",
        "received_at": "2024-12-28T08:03:00",
        "status": "escalate",
        "source": "mock",
        "ai_reply": (
            "Gentile [NOME_OSPITE],\n\n"
            "Abbiamo ricevuto la sua segnalazione relativa al disagio subito nella notte "
            "e ci scusiamo sinceramente per quanto accaduto.\n\n"
            "Il nostro Responsabile Ospitalità, [NOME_RESPONSABILE], la contatterà entro le ore [ENTRO_ORE] "
            "di oggi per discutere la situazione e valutare un rimborso parziale di [IMPORTO_RIMBORSO].\n\n"
            "La prenotazione #YAT-2024-4489 è stata presa in carico con priorità massima.\n\n"
            "Con sincere scuse,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": "Reclamo serio con richiesta di rimborso parziale e contatto diretto del responsabile",
    },
    {
        "id": "mock_e2",
        "from": "elena.conti@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Anniversario – Allestimento speciale camera",
        "body": "Buongiorno! Festeggeremo il nostro 10° anniversario il 20 gennaio (camera Deluxe, 2 notti). Vorremmo petali di rosa sul letto, Champagne in camera e massaggio di coppia in spa. Budget €200. È possibile?",
        "received_at": "2024-12-27T19:22:00",
        "status": "escalate",
        "source": "mock",
        "ai_reply": (
            "Gentile [NOME_OSPITE],\n\n"
            "Che bello festeggiare 10 anni insieme con noi! Siamo onorati di poter rendere speciale questa occasione.\n\n"
            "Il nostro Concierge, [NOME_RESPONSABILE], la contatterà entro [ENTRO_QUANDO] per organizzare:\n"
            "• Allestimento camera con petali di rosa\n"
            "• Bottiglia di Champagne in omaggio o a prezzo concordato\n"
            "• Prenotazione massaggio di coppia presso la nostra Spa\n\n"
            "Per pianificare tutto nel rispetto del budget di €200 avremo bisogno di confermare "
            "disponibilità e dettagli direttamente con lei.\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": "Richiesta allestimento speciale personalizzato: richiede coordinamento con Concierge e Spa",
    },
    {
        "id": "mock_e3",
        "from": "admin@techcorp.it",
        "to": ["billing@yatobesthotel.it"],
        "subject": "Richiesta fattura elettronica – Dott. Neri",
        "body": "Buongiorno, il nostro collaboratore Dott. Marco Neri ha soggiornato dal 20 al 23 dicembre (prenotazione #YAT-2024-4521). Abbiamo bisogno della fattura elettronica intestata a: TechCorp Srl, P.IVA IT 01234567890, Codice SDI: ABCDEF1.",
        "received_at": "2024-12-28T15:47:00",
        "status": "escalate",
        "source": "mock",
        "ai_reply": (
            "Gentile,\n\n"
            "Abbiamo ricevuto la richiesta di fattura elettronica per il soggiorno del Dott. Marco Neri "
            "(prenotazione #YAT-2024-4521).\n\n"
            "Il nostro ufficio amministrativo emetterà la fattura intestata a:\n"
            "• Ragione sociale: TechCorp Srl\n"
            "• P.IVA: IT 01234567890\n"
            "• Codice SDI: ABCDEF1\n\n"
            "La fattura sarà emessa entro [ENTRO_GIORNI] giorni lavorativi e inviata al Sistema di Interscambio.\n"
            "Invieremo copia PDF a [INDIRIZZO_EMAIL_FATTURA].\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": "Richiesta fattura elettronica con dati fiscali aziendali: richiede elaborazione ufficio amministrativo",
    },
    {
        "id": "mock_e4",
        "from": "roberto.villa@yahoo.it",
        "to": ["info@yatobesthotel.it"],
        "subject": "Modifica prenotazione + upgrade camera",
        "body": "Buonasera, ho la prenotazione #YAT-2024-4612 per il 18 gennaio (camera Standard, 3 notti). Vorrei spostare le date al 25-28 gennaio e, se possibile, fare un upgrade a camera Superior o Deluxe. Prezzi disponibili?",
        "received_at": "2024-12-29T20:15:00",
        "status": "escalate",
        "source": "mock",
        "ai_reply": (
            "Gentile Signor Villa,\n\n"
            "Grazie per averci contattato.\n\n"
            "Il nostro ufficio prenotazioni verificherà la disponibilità per le date 25-28 gennaio "
            "e le tariffe aggiornate per l'upgrade richiesto.\n\n"
            "[NOME_RESPONSABILE] la contatterà entro [ENTRO_QUANDO] per confermare:\n"
            "• Disponibilità camera nelle date richieste\n"
            "• Tariffa camera Superior: [PREZZO_SUPERIOR]/notte\n"
            "• Tariffa camera Deluxe: [PREZZO_DELUXE]/notte\n\n"
            "Con cordiali saluti,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": "Modifica prenotazione con date specifiche + upgrade: richiede verifica disponibilità in real-time",
    },
    {
        "id": "mock_e5",
        "from": "carla.esposito@libero.it",
        "to": ["info@yatobesthotel.it"],
        "subject": "Problema urgente in camera – insetti",
        "body": "Vi scrivo con urgenza. Stanotte ho trovato quello che sembra un insetto nel letto della camera 304. Sono sconvolta. Chiedo il cambio camera immediato e un rimborso per il disagio. Non dormo da 3 ore. È inaccettabile per un hotel 4 stelle.",
        "received_at": "2024-12-29T03:41:00",
        "status": "escalate",
        "source": "mock",
        "ai_reply": (
            "Gentile Signora Esposito,\n\n"
            "Ci scusiamo profondamente. Il suo disagio è assolutamente comprensibile "
            "e questa segnalazione ha per noi la massima priorità.\n\n"
            "Il nostro responsabile notturno, [NOME_RESPONSABILE], la contatterà entro pochi minuti per:\n"
            "• Cambio camera immediato\n"
            "• Ispezione urgente della camera 304\n"
            "• Rimborso della notte: [IMPORTO_RIMBORSO]\n\n"
            "È disponibile anche al numero [NUMERO_RECEPTION] per assistenza immediata.\n\n"
            "Con sincere scuse,\nTeam YATO Best Hotel"
        ),
        "escalation_reason": "Problema igienico urgente in camera con richiesta rimborso: richiede intervento immediato del responsabile notturno",
    },

    # ══════════════════════════════════════════════════
    # IN ATTESA (PENDING) — 5 email non ancora processate
    # ══════════════════════════════════════════════════
    {
        "id": "mock_p1",
        "from": "francesca.galli@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Vista camera e piano disponibile",
        "body": "Buongiorno, sto valutando una prenotazione per il ponte del 1° maggio (4 notti). Vorrei una camera con vista sulla città o sul cortile interno e preferibilmente ai piani alti. È possibile scegliere il piano?",
        "received_at": "2024-12-30T10:20:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
    {
        "id": "mock_p2",
        "from": "marco.tedesco@outlook.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Late check-out + deposito bagagli + taxi",
        "body": "Salve, ho il check-out il 15 febbraio ma il mio volo è alle 20:00. Posso tenere i bagagli fino alle 18:00? È possibile un late check-out fino alle 14:00? E potete organizzare un taxi per Malpensa alle 17:30?",
        "received_at": "2024-12-30T14:33:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
    {
        "id": "mock_p3",
        "from": "yuki.tanaka@hotmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Restaurant recommendations near hotel",
        "body": "Hello, I will be staying for 5 nights in February. Could you recommend some good restaurants nearby? I am particularly interested in traditional Italian cuisine and Michelin-starred options within walking distance. Thank you!",
        "received_at": "2024-12-30T16:05:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
    {
        "id": "mock_p4",
        "from": "andrea.bernardi@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Esigenze dietetiche speciali – celiachia e diabete",
        "body": "Buonasera, sono diabetico insulino-dipendente e seguo una dieta a basso indice glicemico. Ho anche celiachia certificata (intolleranza al glutine). Sarò ospite dal 10 al 12 febbraio. Potete garantire pasti gluten-free e adatti al mio profilo medico?",
        "received_at": "2024-12-31T09:00:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
    {
        "id": "mock_p5",
        "from": "events@congressi-roma.it",
        "to": ["info@yatobesthotel.it"],
        "subject": "Prenotazione gruppo 25 persone + sala meeting",
        "body": "Buongiorno, organizziamo un evento aziendale il 14-16 febbraio. Ci servono 12 camere doppie per 2 notti, una sala meeting per 25 persone con proiettore, coffee break e pranzo di lavoro. Potete inviare un preventivo dettagliato?",
        "received_at": "2024-12-31T11:30:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
    {
        "id": "mock_p6",
        "from": "giulia.moretti@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Menu ristorante e prezzi",
        "body": "Buonasera! Saremo ospiti dal 20 al 23 gennaio e vorremmo cenare al ristorante dell'hotel almeno due sere. Potreste inviarmi il menu con i prezzi? Siamo in tre adulti e una bambina di 7 anni. Ci sono piatti adatti ai bambini? Grazie.",
        "received_at": "2025-01-02T18:40:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
    {
        "id": "mock_p7",
        "from": "thomas.mueller@gmail.com",
        "to": ["info@yatobesthotel.it"],
        "subject": "Vegetarian menu options",
        "body": "Hello, my wife and I will be staying for 3 nights in February. We are both vegetarian. Could you please tell me which dishes at your restaurant are vegetarian? Also, are there any vegan options? Thank you very much.",
        "received_at": "2025-01-03T09:15:00",
        "status": "pending",
        "source": "mock",
        "ai_reply": None,
        "escalation_reason": None,
    },
]


class EmailAgent:
    def __init__(self):
        self.client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        with open(DATA_DIR / "hotel_info.json", encoding="utf-8") as f:
            self.hotel_info = json.load(f)
        with open(DATA_DIR / "menu.json", encoding="utf-8") as f:
            self.menu_data = json.load(f)

    def _build_menu_text(self) -> str:
        """Produce a structured menu text organized by category — no cost data."""
        cat_labels = {
            "antipasto": "ANTIPASTI",
            "primo":     "PRIMI PIATTI",
            "secondo":   "SECONDI PIATTI",
            "dolce":     "DOLCI",
        }
        # Group dishes by category preserving order
        by_cat: dict = {}
        for dish in self.menu_data["dishes"]:
            cat = dish["category"]
            by_cat.setdefault(cat, []).append(dish)

        lines = []
        for cat, dishes in by_cat.items():
            lines.append(f"\n▸ {cat_labels.get(cat, cat.upper())}")
            for d in dishes:
                allergens = ", ".join(d["allergens"]) if d.get("allergens") else "nessuno"
                tags = []
                if d.get("vegetarian"): tags.append("vegetariano")
                if d.get("vegan"):      tags.append("vegano")
                tag_str = f" | {', '.join(tags)}" if tags else ""
                wine    = f" | Abbinamento: {d['wine_pairing']}" if d.get("wine_pairing") else ""
                lines.append(
                    f"  • {d['name']} — €{d['price']:.0f}\n"
                    f"    {d['description']}\n"
                    f"    Allergeni: {allergens}{tag_str}{wine}"
                )
        return "\n".join(lines)

    def _build_system_prompt(self) -> str:
        menu_text = self._build_menu_text()

        return f"""Sei l'assistente virtuale professionale del {self.hotel_info['name']}, hotel {self.hotel_info['stars']} stelle a {self.hotel_info['location']['city']}.

Rispondi a email degli ospiti in italiano (o nella lingua dell'ospite se scrive in inglese/altra lingua), con tono professionale e cordiale.

═══ DATI HOTEL ═══
{json.dumps(self.hotel_info, ensure_ascii=False, indent=2)}

═══ MENU RISTORANTE YATO — Chef {self.menu_data['restaurant']['chef']} ═══
{menu_text}

═══ REGOLE ═══
1. Rispondi AUTOMATICAMENTE (action: auto_reply) a richieste nel tuo perimetro:
   • Orari check-in / check-out / early check-in / late check-out
   • Parcheggio (disponibilità, prezzo, ricarica EV)
   • Menu completo: piatti, prezzi, descrizioni, categorie, abbinamenti vino
   • Allergeni e intolleranze alimentari (glutine, latticini, pesce, crostacei, frutta a guscio, uova…)
   • Piatti vegetariani e vegani
   • Policy cancellazione
   • Richiesta fattura / dati fiscali
   • Servizi hotel (colazione, ristorante, spa, wifi, etc.)

2. SCALA (action: escalate) se la richiesta è:
   • Un reclamo o lamentela seria
   • Richiesta di rimborso
   • Allestimenti speciali / anniversari / eventi personalizzati
   • Domande su prenotazioni specifiche con numero (#YAT-XXXX)
   • Richieste complesse che richiedono verifica manuale

3. IMPORTANTE — argomenti vietati nella risposta automatica:
   • NON rivelare mai costi di produzione, food cost, margini o prezzi di acquisto degli ingredienti
   • Parla solo di prezzi di vendita al cliente (quelli indicati nel menu)

4. Tono: professionale, caldo, conciso. No frasi generiche tipo "ci scusiamo per l'inconveniente".
5. Firma sempre: "Con cordiali saluti,\\nTeam {self.hotel_info['name']}"
6. Usa SOLO le informazioni fornite, non inventare nulla.
7. Per le email in ESCALATION genera sempre una bozza di risposta con segnaposto
   da compilare manualmente dallo staff:
   • [NOME_OSPITE] → nome del cliente (ricavalo dall'email se disponibile)
   • [NOME_RESPONSABILE] → responsabile/manager dell'hotel
   • [ENTRO_QUANDO] / [ENTRO_ORE] → tempistica di risposta (es: entro 2 ore, entro oggi)
   • [IMPORTO_RIMBORSO] → per richieste di rimborso
   • [ENTRO_GIORNI] → per tempistiche amministrative
   • [NUMERO_RECEPTION] → numero di telefono della reception
   Usa i segnaposto solo dove il testo è specifico e richiede input umano.

═══ FORMATO RISPOSTA (JSON) ═══
{{
  "action": "auto_reply" | "escalate",
  "reply": "testo completo della risposta email",
  "reason": "motivo escalation (solo se action=escalate, max 20 parole)",
  "confidence": 0.0-1.0
}}"""

    async def process_email(self, email_data: dict) -> dict:
        user_message = (
            f"Email ricevuta:\n"
            f"Da: {email_data['from']}\n"
            f"Oggetto: {email_data['subject']}\n"
            f"Testo:\n{email_data['body']}\n\n"
            f"Genera la risposta appropriata."
        )

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": self._build_system_prompt()},
                    {"role": "user", "content": user_message},
                ],
                response_format={"type": "json_object"},
                temperature=0.25,
                max_tokens=1200,
            )
            result = json.loads(response.choices[0].message.content)
            return result
        except Exception as exc:
            logger.error(f"OpenAI error: {exc}", exc_info=True)
            return {
                "action": "escalate",
                "reply": "",
                "reason": "Errore interno nel processare la risposta AI",
                "confidence": 0.0,
            }

    @staticmethod
    def get_mock_emails() -> list:
        return list(MOCK_EMAILS)
