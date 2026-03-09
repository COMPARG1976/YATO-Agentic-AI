# YATO Agentic AI — Documento dei Requisiti

> Hotel: **YATO Best Hotel** ★★★★ · Via Montenapoleone 12, Milano
> Progetto: `C:\20.PROGETTI_CLAUDE_CODE\30.YATO_AGENTIC_AI`
> Versione: 1.0 · Aggiornato: 2025-01

---

## 1. Panoramica

Prototipo di **due agenti AI** per la gestione operativa di un hotel di lusso,
basati su OpenAI GPT-4o con interfaccia React e backend FastAPI.

---

## 2. Agente 1 — Email Reply Agent

### 2.1 Ricezione email

| Canale | Meccanismo | Configurazione |
|--------|-----------|----------------|
| **Gmail IMAP** | Polling ogni 30 s sulla inbox Gmail dell'hotel | `GMAIL_USER` + `GMAIL_APP_PASSWORD` nel `.env` |
| **SMTP locale** | Listener porta 1025 (test dalla stessa macchina) | `SMTP_HOST=127.0.0.1`, `SMTP_PORT=1025` nel `.env` |

### 2.2 Classificazione automatica (AI)

Ogni email in arrivo viene **immediatamente** processata da GPT-4o e classificata in:

| Categoria | Trigger | Comportamento |
|-----------|---------|---------------|
| **Auto-risposta** | Richieste standard (check-in/out, parcheggio, allergeni, cancellazione, WiFi, colazione) | Risposta inviata automaticamente; badge verde |
| **Escalation** | Reclami, rimborsi, eventi speciali, richieste con numero prenotazione, problemi urgenti | Bozza con `[PLACEHOLDER]` per staff; badge rosso |
| **In attesa** | Email nuova non ancora processata | Pulsante "Genera risposta AI" disponibile |

### 2.3 Risposta AI

- **Auto-reply**: risposta completa pronta, inviata automaticamente (Gmail poller) o mostrata per invio manuale
- **Escalation**: bozza editabile con segnaposto:
  - `[NOME_OSPITE]` — nome cliente (estratto automaticamente se disponibile)
  - `[NOME_RESPONSABILE]` — manager/responsabile dell'hotel
  - `[ENTRO_QUANDO]` / `[ENTRO_ORE]` — tempistica di contatto
  - `[IMPORTO_RIMBORSO]` — importo rimborso proposto
  - `[NUMERO_RECEPTION]` — telefono reception
  - `[ENTRO_GIORNI]` — giorni per pratiche amministrative
- **Pending**: pulsante "Genera risposta AI" o "Rispondi manualmente" (template precompilato)

### 2.4 UI — Email Agent

- **Liste filtrabili**: clic sulle card statistiche (Totali / In attesa / Auto-risposta / Escalation) filtra la lista
- **Split view**: lista email a sinistra, dettaglio + risposta a destra
- **Real-time**: aggiornamenti via WebSocket su arrivo nuove email e cambio stato
- **Toast notifications**: notifiche non bloccanti per nuove email e risultati AI
- **Source badge**: etichetta visiva (Gmail / SMTP / Mock) su ogni email
- **Bozza editabile**: textarea con la risposta AI pre-caricata, modificabile prima dell'invio
- **"Prendi in carico"**: pulsante per email in escalation (assegnazione manuale)

### 2.5 Mock email di esempio

| # | Categoria | Oggetto |
|---|-----------|---------|
| 1–5 | Auto-risposta | Orari check-in, parcheggio EV, allergie menu, cancellazione, colazione+WiFi |
| 6–10 | Escalation | Reclamo rumore notturno, anniversario speciale, fattura aziendale, modifica prenotazione, insetti in camera |
| 11–15 | In attesa | Vista camera, late check-out+taxi, ristoranti vicini, dieta medica, prenotazione gruppo |

---

## 3. Agente 2 — Revenue Menu Agent

### 3.1 Dashboard KPI

| KPI | Descrizione |
|-----|------------|
| Revenue 90 giorni | Fatturato totale ristorante (ultimi 90gg) |
| Margine medio | Percentuale margine medio su tutti i piatti |
| Best Seller | Piatto con più vendite (qty) |
| Piatti fuori target | Conteggio piatti con food cost > 30% |

### 3.2 Analisi menu

- **Tabella piatti**: nome, categoria, prezzo, food cost%, margine%, qty venduta, trend (↑↓—)
- **Semaforo margine**:
  - 🟢 Verde: margine ≥ 70% (food cost ≤ 30%)
  - 🟡 Ambra: margine 60–70% (food cost 30–40%)
  - 🔴 Rosso: margine < 60% (food cost > 40%)
- **Grafici**:
  - Barre orizzontali: Top 10 piatti per revenue (colore per stato margine)
  - Torta: revenue per categoria (Antipasti / Primi / Secondi / Dolci)

### 3.3 Chat AI con fonti esterne

- Modello: GPT-4o con **tool calling**
- Tool 1 — `search_web`: ricerca web via **Serper API** (Google `gl=it`)
  - Usato per: prezzi competitor, trend di mercato, recensioni Gambero Rosso
- Tool 2 — `get_local_data`: accesso ai dati interni (menu + vendite 90gg)
- **Streaming SSE**: risposta in tempo reale (chunked)
- **Stato ricerca**: mostra "🔍 *Ricerca in corso:* query" mentre il tool è attivo
- **Contesto multi-turno**: conversazione con memoria dei messaggi precedenti
- **Quick prompts**: pulsanti di avvio rapido ("Quali piatti rimuovere?", "Cerca trend 2025", "Prezzi Branzino su Gambero Rosso")

### 3.4 Analisi AI completa

- Pulsante "Analisi AI completa" → GPT-4o analizza l'intero menu
- Output strutturato in 4 sezioni:
  - 🚀 Piatti da spingere
  - 🗑️ Piatti da rimuovere
  - 💰 Piatti da aggiustare prezzo
  - ⚠️ Piatti sotto marginalità

---

## 4. Dati di riferimento (Mock JSON)

| File | Contenuto |
|------|-----------|
| `backend/data/hotel_info.json` | Info hotel, politiche, dati fiscali |
| `backend/data/menu.json` | 20 piatti italiani con prezzo, food cost, allergeni, abbinamenti vino |
| `backend/data/sales.json` | Vendite 90 giorni: qty, revenue, trend per piatto; top pairing; breakdown mensile |

---

## 5. Infrastruttura

### 5.1 Stack tecnologico

| Layer | Tecnologia | Versione |
|-------|-----------|---------|
| Backend | Python + FastAPI | 3.11 / 0.115 |
| AI | OpenAI GPT-4o | API v1 |
| Web search | Serper API | REST |
| SMTP | aiosmtpd | 1.4.6 |
| IMAP/SMTP Gmail | imaplib / smtplib | stdlib |
| Frontend | React + Vite + Tailwind CSS | 18 / 5 / 3 |
| Grafici | Recharts | 2.x |
| Animazioni | Framer Motion | 11.x |
| Container | Docker + Docker Compose | 28.x |
| Proxy frontend | nginx | alpine |

### 5.2 Porte

| Porta | Servizio | Note |
|-------|---------|------|
| `8001` | Backend FastAPI | API REST + WebSocket |
| `3000` | Frontend React/nginx | SPA |
| `1025` | SMTP locale | Test dalla stessa macchina |

> **Nessun conflitto** con il progetto `20.IT_RESOURCE_MGMT` (porte 8000, 8080, 5432, 5173)

### 5.3 Variabili d'ambiente (`.env`)

| Variabile | Obbligatoria | Descrizione |
|-----------|-------------|-------------|
| `OPENAI_API_KEY` | ✅ | Chiave API OpenAI |
| `SERPER_API_KEY` | ✅ | Chiave Serper per web search |
| `SMTP_HOST` | No | `127.0.0.1` locale, `0.0.0.0` in Docker |
| `SMTP_PORT` | No | Default: `1025` |
| `GMAIL_USER` | No | Email Gmail dell'hotel (es. `hotel@gmail.com`) |
| `GMAIL_APP_PASSWORD` | No | App Password Gmail (16 caratteri, senza spazi) |

### 5.4 Comandi principali

```bash
# Avvio completo Docker
docker compose -f C:/20.PROGETTI_CLAUDE_CODE/30.YATO_AGENTIC_AI/docker-compose.yml up --build

# Riavvio backend con reload env vars
docker compose -f C:/20.PROGETTI_CLAUDE_CODE/30.YATO_AGENTIC_AI/docker-compose.yml up -d --force-recreate backend

# Health check
curl -s http://localhost:8001/api/health

# Test invio email locale (Git Bash)
printf "From: test@gmail.com\r\nTo: hotel@yato.com\r\nSubject: Test\r\n\r\nCorpo email\r\n" \
  | curl smtp://localhost:1025 --mail-from "test@gmail.com" --mail-rcpt "hotel@yato.com" -T -
```

---

## 6. UX Requirements

- **Tema**: luxury hospitality (navy `#1e3a5f` + gold `#b8860b` + cream)
- **Sidebar**: collassabile, navigazione Dashboard / Email Agent / Revenue Agent
- **Indicatore AI**: dot verde "AI Online" in sidebar
- **Responsive**: layout desktop-first ottimizzato
- **Accessibilità**: badge colorati con icone (non solo colore)
- **Real-time**: WebSocket per email, SSE per chat streaming
- **No reload**: tutti gli aggiornamenti senza refresh pagina

---

## 7. Limitazioni attuali del prototipo

| Limitazione | Note |
|-------------|------|
| Dati mock | Vendite e menu sono dati fittizi (JSON statici) |
| Invio email | "Invia risposta" è cosmetic (non invia realmente via SMTP salvo Gmail poller) |
| Autenticazione | Nessuna autenticazione utente implementata |
| Persistenza | Email e sessioni in memoria (reset a ogni riavvio) |
| Scala | Singola istanza; nessun database |
