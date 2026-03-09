import { useEffect, useRef, useState, useCallback } from 'react'
import {
  Mail, RefreshCw, Zap, AlertTriangle, CheckCircle, Clock,
  Inbox, Send, User, Filter, Edit3, MailCheck, X, Bot,
} from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import axios from 'axios'

const API    = import.meta.env.VITE_API_URL || ''
const WS_URL = (import.meta.env.VITE_WS_URL || 'ws://localhost:8001').replace(/^http/, 'ws')

// ── helpers ───────────────────────────────────────────────────────────────────

const STATUS_MAP = {
  auto_reply: { cls: 'badge-green',  Icon: CheckCircle,   label: 'Auto-risposta', filter: 'auto_reply' },
  escalate:   { cls: 'badge-red',    Icon: AlertTriangle, label: 'Escalation',    filter: 'escalate'   },
  pending:    { cls: 'badge-amber',  Icon: Clock,         label: 'In attesa',     filter: 'pending'    },
}
const badge = (status) => STATUS_MAP[status] ?? STATUS_MAP.pending

function fmtTime(iso) {
  return new Date(iso).toLocaleString('it-IT', {
    day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
  })
}

function SourceTag({ source }) {
  if (source === 'gmail') return (
    <span className="badge flex items-center gap-1 bg-red-50 text-red-600 border border-red-200">
      <Mail size={10} /> Gmail
    </span>
  )
  return <span className="badge badge-gray">Mock</span>
}

// Template per risposta manuale vuota
const MANUAL_TEMPLATE = `Gentile [NOME_OSPITE],

Grazie per averci contattato.

[INSERIRE_RISPOSTA]

Rimaniamo a disposizione per qualsiasi chiarimento.

Con cordiali saluti,
Team YATO Best Hotel`

// ── componente principale ─────────────────────────────────────────────────────

export default function EmailAgent() {
  const [emails,         setEmails]        = useState([])
  const [selected,       setSelected]      = useState(null)
  const [generating,     setGenerating]    = useState(false)
  const [activeFilter,   setActiveFilter]  = useState('all')
  const [draftReply,     setDraftReply]    = useState('')
  const [replySent,      setReplySent]     = useState(false)
  const [manualMode,     setManualMode]    = useState(false)
  const [toasts,         setToasts]        = useState([])
  const [refreshing,     setRefreshing]    = useState(false)
  const wsRef = useRef(null)

  // ── email corrente (sincronizzata con lista) ──────────────────────────────
  const currentEmail = selected
    ? (emails.find(e => e.id === selected.id) ?? selected)
    : null

  // ── reset bozza quando cambia email selezionata ───────────────────────────
  useEffect(() => {
    if (!selected) { setDraftReply(''); return }
    const em = emails.find(e => e.id === selected.id) ?? selected
    setReplySent(em.reply_sent ?? false)
    setManualMode(false)
    setDraftReply(em.ai_reply || MANUAL_TEMPLATE)
  }, [selected?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── carica email ──────────────────────────────────────────────────────────
  const loadEmails = useCallback(async (showFeedback = false) => {
    if (showFeedback) setRefreshing(true)
    try {
      const { data } = await axios.get(`${API}/api/emails`)
      setEmails(data.emails ?? [])
      if (showFeedback) addToast(`🔄 ${data.emails?.length ?? 0} email aggiornate`, 'info')
    } catch {
      if (showFeedback) addToast('❌ Impossibile connettersi al backend', 'error')
    } finally {
      if (showFeedback) setRefreshing(false)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { loadEmails() }, [loadEmails])

  // ── WebSocket ─────────────────────────────────────────────────────────────
  useEffect(() => {
    const connect = () => {
      const ws = new WebSocket(`${WS_URL}/ws/emails`)
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data)
          if (msg.type === 'new_email') {
            setEmails(prev => [msg.data, ...prev])
            addToast(`📨 Nuova email: "${msg.data.subject}"`, 'info')
          }
          if (msg.type === 'email_updated') {
            setEmails(prev => prev.map(e => e.id === msg.data.id ? msg.data : e))
            setSelected(prev => prev?.id === msg.data.id ? msg.data : prev)
            // aggiorna bozza se l'email selezionata è appena stata processata
            setSelected(prev => {
              if (prev?.id === msg.data.id && msg.data.ai_reply && !prev.ai_reply) {
                setDraftReply(msg.data.ai_reply)
              }
              return prev?.id === msg.data.id ? msg.data : prev
            })
            if (msg.data.status === 'auto_reply')
              addToast(`✅ Auto-risposta inviata: "${msg.data.subject}"`, 'success')
            else if (msg.data.status === 'escalate')
              addToast(`⚠️ Escalation: "${msg.data.subject}"`, 'warning')
          }
        } catch {}
      }
      ws.onclose = () => setTimeout(connect, 3000)
      wsRef.current = ws
    }
    connect()
    return () => wsRef.current?.close()
  }, [])

  // ── toast ─────────────────────────────────────────────────────────────────
  const addToast = (msg, type = 'info') => {
    const id = Date.now()
    setToasts(t => [...t, { id, msg, type }])
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4000)
  }

  // ── genera risposta AI ────────────────────────────────────────────────────
  const generateReply = async (emailId) => {
    setGenerating(true)
    try {
      const { data } = await axios.post(`${API}/api/emails/${emailId}/reply`)
      await loadEmails()
      if (data.reply) setDraftReply(data.reply)
      addToast(
        data.action === 'auto_reply' ? '✅ Risposta generata' : '⚠️ Escalation rilevata',
        data.action === 'auto_reply' ? 'success' : 'warning',
      )
    } catch {
      addToast('❌ Errore nella generazione', 'error')
    } finally {
      setGenerating(false)
    }
  }

  // ── invia risposta (cosmetic) ─────────────────────────────────────────────
  const handleSend = () => {
    setReplySent(true)
    addToast('✅ Risposta inviata!', 'success')
  }

  // ── stats + filtro ────────────────────────────────────────────────────────
  const stats = {
    total:      emails.length,
    pending:    emails.filter(e => e.status === 'pending').length,
    auto_reply: emails.filter(e => e.status === 'auto_reply').length,
    escalate:   emails.filter(e => e.status === 'escalate').length,
  }

  const sortedEmails = [...emails].sort(
    (a, b) => new Date(b.received_at) - new Date(a.received_at)
  )

  const filteredEmails = activeFilter === 'all'
    ? sortedEmails
    : sortedEmails.filter(e => e.status === activeFilter)

  const STAT_CARDS = [
    { label: 'Totali',       value: stats.total,      Icon: Inbox,        color: 'text-navy-600',    bg: 'bg-navy-50',    key: 'all'        },
    { label: 'In attesa',    value: stats.pending,    Icon: Clock,        color: 'text-amber-600',   bg: 'bg-amber-50',   key: 'pending'    },
    { label: 'Auto-risposta',value: stats.auto_reply, Icon: CheckCircle,  color: 'text-emerald-600', bg: 'bg-emerald-50', key: 'auto_reply' },
    { label: 'Escalation',   value: stats.escalate,   Icon: AlertTriangle,color: 'text-red-600',     bg: 'bg-red-50',     key: 'escalate'   },
  ]

  // ── render ────────────────────────────────────────────────────────────────
  return (
    <div className="h-full flex flex-col gap-4 max-w-7xl mx-auto">

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-800 flex items-center gap-2">
            <Mail size={22} className="text-navy-600" /> Email Agent
          </h1>
          <p className="text-sm text-navy-500 mt-0.5">
            Classificazione AI automatica · auto-risposta · escalation con bozza
          </p>
        </div>
        <button
          onClick={() => loadEmails(true)}
          disabled={refreshing}
          className="btn-ghost flex items-center gap-2 disabled:opacity-50"
        >
          <RefreshCw size={14} className={refreshing ? 'animate-spin' : ''} />
          {refreshing ? 'Aggiornamento…' : 'Aggiorna'}
        </button>
      </div>

      {/* Stats — anche filtri cliccabili */}
      <div className="grid grid-cols-4 gap-3">
        {STAT_CARDS.map(s => {
          const isActive = activeFilter === s.key
          return (
            <button
              key={s.key}
              onClick={() => setActiveFilter(s.key)}
              className={`card py-3 px-4 flex items-center gap-3 cursor-pointer text-left transition-all duration-150
                ${isActive
                  ? 'ring-2 ring-navy-500 shadow-card-hover'
                  : 'hover:shadow-card-hover'}`}
            >
              <div className={`w-8 h-8 rounded-lg ${s.bg} flex items-center justify-center`}>
                <s.Icon size={16} className={s.color} />
              </div>
              <div>
                <p className="text-xs text-navy-400 flex items-center gap-1">
                  {isActive && <Filter size={9} className="text-navy-500" />}
                  {s.label}
                </p>
                <p className="text-lg font-bold text-navy-800">{s.value}</p>
              </div>
            </button>
          )
        })}
      </div>

      {/* Panel principale */}
      <div className="flex gap-4 flex-1 min-h-0">

        {/* Lista email */}
        <div className="w-80 flex-shrink-0 flex flex-col gap-2 overflow-y-auto pr-1">
          {/* Indicatore filtro attivo */}
          {activeFilter !== 'all' && (
            <div className="flex items-center justify-between px-1">
              <span className="text-xs text-navy-500 flex items-center gap-1">
                <Filter size={10} />
                Filtro: <strong>{STAT_CARDS.find(s => s.key === activeFilter)?.label}</strong>
              </span>
              <button
                onClick={() => setActiveFilter('all')}
                className="text-xs text-navy-400 hover:text-navy-700 flex items-center gap-0.5"
              >
                <X size={10} /> Rimuovi
              </button>
            </div>
          )}

          {filteredEmails.length === 0 && (
            <div className="card text-center py-12 text-navy-400">
              <Inbox size={32} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm">Nessuna email in questa categoria</p>
            </div>
          )}

          {filteredEmails.map((email) => {
            const { Icon, cls } = badge(email.status)
            const isSel = currentEmail?.id === email.id
            return (
              <motion.button
                key={email.id}
                layout
                onClick={() => setSelected(email)}
                className={`w-full text-left rounded-xl p-3.5 border transition-all duration-150
                  ${isSel
                    ? 'bg-navy-800 border-navy-700 shadow-lg'
                    : 'bg-white border-navy-100 hover:border-navy-300 hover:shadow-card'
                  }`}
              >
                <div className="flex items-start justify-between gap-2 mb-1">
                  <div className={`flex items-center gap-1.5 text-xs font-semibold truncate
                    ${isSel ? 'text-white' : 'text-navy-700'}`}>
                    <User size={11} className="flex-shrink-0" />
                    <span className="truncate">
                      {email.from.split('<')[0].trim() || email.from}
                    </span>
                  </div>
                  <Icon size={13} className={
                    isSel
                      ? (email.status === 'auto_reply' ? 'text-emerald-400'
                        : email.status === 'escalate' ? 'text-red-400' : 'text-amber-400')
                      : (email.status === 'auto_reply' ? 'text-emerald-500'
                        : email.status === 'escalate' ? 'text-red-500' : 'text-amber-500')
                  } />
                </div>
                <p className={`text-sm font-medium truncate mb-1
                  ${isSel ? 'text-white' : 'text-navy-800'}`}>
                  {email.subject}
                </p>
                <p className={`text-xs truncate mb-2
                  ${isSel ? 'text-navy-300' : 'text-navy-400'}`}>
                  {email.body?.slice(0, 60)}…
                </p>
                <div className="flex items-center justify-between">
                  <span className={`text-[10px] ${isSel ? 'text-navy-400' : 'text-navy-400'}`}>
                    {fmtTime(email.received_at)}
                  </span>
                  <SourceTag source={email.source} />
                </div>
              </motion.button>
            )
          })}
        </div>

        {/* Pannello dettaglio */}
        <div className="flex-1 min-w-0">
          {!currentEmail ? (
            <div className="card h-full flex items-center justify-center text-navy-400">
              <div className="text-center">
                <Mail size={48} className="mx-auto mb-3 opacity-20" />
                <p className="text-sm font-medium">Seleziona un'email</p>
                <p className="text-xs mt-1">per visualizzare il contenuto e gestire la risposta</p>
              </div>
            </div>
          ) : (
            <AnimatePresence mode="wait">
              <motion.div
                key={currentEmail.id}
                initial={{ opacity: 0, x: 12 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -12 }}
                transition={{ duration: 0.2 }}
                className="card h-full flex flex-col gap-5 overflow-y-auto"
              >
                {/* Header email */}
                <div className="border-b border-navy-100 pb-4">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <h2 className="text-lg font-bold text-navy-800 mb-1">
                        {currentEmail.subject}
                      </h2>
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-xs text-navy-500">
                          Da: <strong>{currentEmail.from}</strong>
                        </span>
                        <span className="text-xs text-navy-400">
                          {fmtTime(currentEmail.received_at)}
                        </span>
                        <SourceTag source={currentEmail.source} />
                        {(() => {
                          const b = badge(currentEmail.status)
                          return (
                            <span className={`badge ${b.cls} flex items-center gap-1`}>
                              <b.Icon size={10} /> {b.label}
                            </span>
                          )
                        })()}
                      </div>
                    </div>

                    {/* Pulsante genera (solo pending) */}
                    {currentEmail.status === 'pending' && (
                      generating ? (
                        <div className="flex items-center gap-2 text-sm text-navy-500 flex-shrink-0">
                          <RefreshCw size={14} className="animate-spin" /> Elaborazione AI…
                        </div>
                      ) : (
                        <button
                          onClick={() => generateReply(currentEmail.id)}
                          className="btn-primary flex items-center gap-2 flex-shrink-0"
                        >
                          <Zap size={14} /> Genera risposta AI
                        </button>
                      )
                    )}
                  </div>
                </div>

                {/* Messaggio originale */}
                <div>
                  <p className="text-xs font-semibold text-navy-400 uppercase tracking-wide mb-2">
                    Messaggio originale
                  </p>
                  <div className="bg-navy-50 rounded-xl p-4 text-sm text-navy-700 whitespace-pre-wrap leading-relaxed">
                    {currentEmail.body}
                  </div>
                </div>

                {/* ── AUTO-REPLY ── */}
                {currentEmail.status === 'auto_reply' && (
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <p className="text-xs font-semibold text-navy-400 uppercase tracking-wide flex items-center gap-1.5">
                        <CheckCircle size={11} className="text-emerald-500" />
                        Risposta generata dall'AI
                      </p>
                      {(replySent || currentEmail.reply_sent) && (
                        <span className="flex items-center gap-1 text-xs text-emerald-600 font-semibold">
                          <MailCheck size={13} /> Inviata automaticamente
                        </span>
                      )}
                    </div>
                    <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-4 text-sm text-navy-700 whitespace-pre-wrap leading-relaxed">
                      {currentEmail.ai_reply}
                    </div>
                    <p className="flex items-center gap-1 text-[10px] text-navy-400 mt-1.5">
                      <Bot size={10} /> Risposta generata automaticamente da AI · YATO Best Hotel
                    </p>
                    {!replySent && !currentEmail.reply_sent && (
                      <div className="mt-3 flex gap-2">
                        <button onClick={handleSend} className="btn-primary flex items-center gap-1.5 text-xs py-1.5">
                          <Send size={12} /> Invia risposta
                        </button>
                        <button className="btn-ghost text-xs py-1.5">
                          Modifica prima di inviare
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* ── ESCALATION ── */}
                {currentEmail.status === 'escalate' && (
                  <div className="flex flex-col gap-3">
                    {/* Badge motivo */}
                    <div className="bg-red-50 border border-red-200 rounded-xl p-4">
                      <div className="flex items-start gap-2">
                        <AlertTriangle size={15} className="text-red-500 flex-shrink-0 mt-0.5" />
                        <div>
                          <p className="text-sm text-red-700 font-semibold">
                            Richiede intervento umano
                          </p>
                          {currentEmail.escalation_reason && (
                            <p className="text-sm text-red-600 mt-0.5">
                              {currentEmail.escalation_reason}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Textarea bozza editabile */}
                    <div>
                      <div className="flex items-center justify-between mb-1.5">
                        <p className="text-xs font-semibold text-navy-400 uppercase tracking-wide flex items-center gap-1.5">
                          <Edit3 size={11} /> Bozza risposta — modifica e invia
                        </p>
                        <span className="text-[10px] text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full">
                          Compila i campi [IN_MAIUSCOLO]
                        </span>
                      </div>
                      <textarea
                        className="w-full min-h-[180px] text-sm text-navy-700 bg-white border border-amber-200 rounded-xl p-4
                          leading-relaxed focus:outline-none focus:ring-2 focus:ring-amber-300 resize-y font-mono"
                        value={draftReply}
                        onChange={e => setDraftReply(e.target.value)}
                        placeholder="Bozza risposta…"
                      />
                    </div>

                    {replySent ? (
                      <span className="flex items-center gap-1.5 text-xs text-emerald-600 font-semibold">
                        <MailCheck size={14} /> Risposta inviata
                      </span>
                    ) : (
                      <div className="flex gap-2">
                        <button onClick={handleSend} className="btn-primary flex items-center gap-1.5 text-xs py-1.5">
                          <Send size={12} /> Invia risposta
                        </button>
                        <button className="btn-ghost text-xs py-1.5 text-amber-700 border border-amber-200 bg-amber-50 hover:bg-amber-100">
                          <AlertTriangle size={11} className="inline mr-1" />
                          Prendi in carico
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* ── PENDING: opzione risposta manuale ── */}
                {currentEmail.status === 'pending' && !generating && (
                  <div>
                    {!manualMode ? (
                      <button
                        onClick={() => { setManualMode(true); setDraftReply(MANUAL_TEMPLATE) }}
                        className="btn-ghost text-xs flex items-center gap-1.5"
                      >
                        <Edit3 size={12} /> Rispondi manualmente (senza AI)
                      </button>
                    ) : (
                      <div className="flex flex-col gap-3">
                        <p className="text-xs font-semibold text-navy-400 uppercase tracking-wide flex items-center gap-1.5">
                          <Edit3 size={11} /> Risposta manuale
                        </p>
                        <textarea
                          className="w-full min-h-[160px] text-sm text-navy-700 bg-white border border-navy-200 rounded-xl p-4
                            leading-relaxed focus:outline-none focus:ring-2 focus:ring-navy-300 resize-y"
                          value={draftReply}
                          onChange={e => setDraftReply(e.target.value)}
                        />
                        {replySent ? (
                          <span className="flex items-center gap-1.5 text-xs text-emerald-600 font-semibold">
                            <MailCheck size={14} /> Risposta inviata
                          </span>
                        ) : (
                          <div className="flex gap-2">
                            <button onClick={handleSend} className="btn-primary flex items-center gap-1.5 text-xs py-1.5">
                              <Send size={12} /> Invia risposta
                            </button>
                            <button
                              onClick={() => setManualMode(false)}
                              className="btn-ghost text-xs py-1.5"
                            >
                              Annulla
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

              </motion.div>
            </AnimatePresence>
          )}
        </div>
      </div>

      {/* Toast */}
      <div className="fixed bottom-6 right-6 flex flex-col gap-2 z-50">
        <AnimatePresence>
          {toasts.map(t => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, x: 60, scale: 0.9 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 60, scale: 0.9 }}
              className="bg-navy-800 text-white text-sm px-4 py-3 rounded-xl shadow-xl max-w-xs"
            >
              {t.msg}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  )
}
