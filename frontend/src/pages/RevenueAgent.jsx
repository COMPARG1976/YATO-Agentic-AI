import { useEffect, useRef, useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell,
} from 'recharts'
import {
  TrendingUp, TrendingDown, Minus, Send, Bot, User, RefreshCw,
  Sparkles, AlertTriangle, ArrowUp, ArrowDown, ChevronDown, ChevronRight,
  FlaskConical,
} from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import axios from 'axios'

const API = import.meta.env.VITE_API_URL || ''

const CAT_COLORS = { antipasto: '#4d7ec0', primo: '#c8a04b', secondo: '#2b5fa8', dolce: '#ec8c3d' }
const CAT_LABELS = { antipasto: 'Antipasti', primo: 'Primi', secondo: 'Secondi', dolce: 'Dolci' }

function FlagDot({ flag }) {
  const map = { ok: 'bg-emerald-400', warning: 'bg-amber-400', danger: 'bg-red-500' }
  return <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${map[flag] ?? 'bg-gray-300'}`} />
}

function TrendIcon({ pct }) {
  if (pct > 3) return <TrendingUp size={13} className="text-emerald-500" />
  if (pct < -3) return <TrendingDown size={13} className="text-red-500" />
  return <Minus size={13} className="text-navy-400" />
}

function renderMd(text) {
  return text
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/_(.*?)_/g, '<em>$1</em>')
    .replace(/\n/g, '<br/>')
}

// ── BOM expandable row ───────────────────────────────────
function BomRow({ dish }) {
  const ings = dish.bom_ingredients ?? []
  return (
    <tr>
      <td colSpan={7} className="px-0 py-0 bg-navy-50/70 border-t border-navy-100">
        <div className="px-6 py-3">
          <div className="flex items-center gap-6 mb-2.5 text-[11px] font-semibold text-navy-600">
            <span className="flex items-center gap-1">
              <FlaskConical size={12} className="text-navy-400" />
              BOM — costo ingredienti:
              <span className="text-navy-800 font-bold ml-1">€{dish.ingredient_cost?.toFixed(2)}</span>
            </span>
            <span>
              Costo cucina ({dish.bom_prep_time_min} min × €0.15):
              <span className="text-navy-800 font-bold ml-1">€{dish.kitchen_cost?.toFixed(2)}</span>
            </span>
            <span>
              Costo totale:
              <span className={`font-bold ml-1 ${dish.food_cost_pct > 40 ? 'text-red-600' : dish.food_cost_pct > 30 ? 'text-amber-600' : 'text-emerald-600'}`}>
                €{dish.total_cost?.toFixed(2)}
              </span>
            </span>
          </div>
          {ings.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {ings.map((ing, i) => (
                <span key={i}
                  className="inline-flex items-center gap-1 bg-white border border-navy-100 rounded-lg px-2 py-0.5 text-[10px] text-navy-600">
                  <span className="font-medium text-navy-700">{ing.name}</span>
                  <span className="text-navy-400">{ing.quantity}{ing.unit}</span>
                  <span className="text-emerald-700 font-semibold">€{ing.line_cost?.toFixed(2)}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      </td>
    </tr>
  )
}

export default function RevenueAgent() {
  const [dashboard, setDashboard] = useState(null)
  const [analysis, setAnalysis]   = useState(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [expandedRows, setExpandedRows] = useState(new Set())
  const [messages, setMessages]   = useState([
    { role: 'assistant', content: 'Ciao! Sono il tuo consulente AI per il Ristorante YATO. Posso analizzare i tuoi dati di vendita (food cost da BOM reale), confrontarmi con trend di mercato e simulare il costo di nuovi piatti. Come posso aiutarti?' }
  ])
  const [input, setInput]         = useState('')
  const [streaming, setStreaming]  = useState(false)
  const chatRef = useRef(null)
  const abortRef = useRef(null)

  useEffect(() => {
    axios.get(`${API}/api/revenue/dashboard`).then(r => setDashboard(r.data)).catch(() => {})
  }, [])

  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight
  }, [messages])

  const toggleRow = (id) => {
    setExpandedRows(prev => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  // ── Full AI analysis ─────────────────────────────────
  const runAnalysis = async () => {
    setAnalyzing(true)
    setAnalysis(null)
    try {
      const { data } = await axios.post(`${API}/api/revenue/analyze`)
      setAnalysis(data)
    } catch {}
    setAnalyzing(false)
  }

  // ── Streaming chat ───────────────────────────────────
  const sendMessage = async () => {
    const msg = input.trim()
    if (!msg || streaming) return
    setInput('')

    const history = messages.filter(m => m.role !== 'system')
    setMessages(prev => [...prev, { role: 'user', content: msg }])
    setStreaming(true)
    setMessages(prev => [...prev, { role: 'assistant', content: '', streaming: true }])

    const ctrl = new AbortController()
    abortRef.current = ctrl

    try {
      const resp = await fetch(`${API}/api/revenue/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: msg, history }),
        signal: ctrl.signal,
      })

      const reader  = resp.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let accumulated = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n\n')
        buffer = lines.pop()

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const raw = line.slice(6)
          if (raw === '[DONE]') break
          try {
            const parsed = JSON.parse(raw)
            accumulated += parsed.chunk
            setMessages(prev => {
              const copy = [...prev]
              copy[copy.length - 1] = { role: 'assistant', content: accumulated, streaming: true }
              return copy
            })
          } catch {}
        }
      }

      setMessages(prev => {
        const copy = [...prev]
        copy[copy.length - 1] = { role: 'assistant', content: accumulated, streaming: false }
        return copy
      })
    } catch (e) {
      if (e.name !== 'AbortError') {
        setMessages(prev => {
          const copy = [...prev]
          copy[copy.length - 1] = { role: 'assistant', content: '⚠️ Errore nella risposta. Riprova.', streaming: false }
          return copy
        })
      }
    } finally {
      setStreaming(false)
    }
  }

  const kpis       = dashboard?.kpis
  const dishes     = dashboard?.dishes ?? []
  const categories = dashboard?.categories ?? {}

  const top10   = [...dishes].sort((a, b) => b.revenue_90d - a.revenue_90d).slice(0, 10)
  const pieData = Object.entries(categories).map(([key, val]) => ({
    name:  CAT_LABELS[key] ?? key,
    value: Math.round(val.revenue),
    color: CAT_COLORS[key] ?? '#888',
  }))

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-800 flex items-center gap-2">
            <TrendingUp size={22} className="text-gold-500" /> Revenue Agent
          </h1>
          <p className="text-sm text-navy-500 mt-0.5">Analisi BOM reale · Food cost · Marginalità · Chat AI con fonti esterne</p>
        </div>
        <button onClick={runAnalysis} disabled={analyzing} className="btn-gold flex items-center gap-2">
          {analyzing ? <RefreshCw size={14} className="animate-spin" /> : <Sparkles size={14} />}
          {analyzing ? 'Analisi in corso…' : 'Analisi AI completa'}
        </button>
      </div>

      {/* KPI row */}
      {kpis && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { label: 'Revenue 90 giorni', value: `€${kpis.total_revenue_90d.toLocaleString('it-IT', { maximumFractionDigits: 0 })}`, sub: null, color: 'text-emerald-600', bg: 'bg-emerald-50' },
            { label: 'Margine medio', value: `${kpis.avg_margin_pct}%`, sub: 'target 70%', color: kpis.avg_margin_pct >= 70 ? 'text-emerald-600' : 'text-amber-600', bg: kpis.avg_margin_pct >= 70 ? 'bg-emerald-50' : 'bg-amber-50' },
            { label: 'Best Seller', value: kpis.best_seller, sub: `${kpis.best_seller_qty} pz / 90gg`, color: 'text-navy-700', bg: 'bg-navy-50' },
            { label: 'Piatti fuori target', value: kpis.dishes_under_target, sub: `food cost > ${kpis.target_food_cost_pct}%`, color: 'text-red-600', bg: 'bg-red-50' },
          ].map((k, i) => (
            <motion.div
              key={k.label}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.07 }}
              className="card"
            >
              <p className="text-xs text-navy-400 font-medium mb-1">{k.label}</p>
              <p className={`text-xl font-bold ${k.color} leading-tight`}>{k.value}</p>
              {k.sub && <p className="text-xs text-navy-400 mt-0.5">{k.sub}</p>}
            </motion.div>
          ))}
        </div>
      )}

      {/* Charts + Chat */}
      <div className="grid md:grid-cols-5 gap-5">
        {/* Charts col */}
        <div className="md:col-span-3 space-y-5">
          {/* Bar chart */}
          <div className="card">
            <p className="text-sm font-semibold text-navy-700 mb-4">Revenue per piatto (Top 10 · 90 giorni)</p>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={top10} layout="vertical" margin={{ left: 8, right: 16 }}>
                <XAxis type="number" tickFormatter={v => `€${(v/1000).toFixed(1)}k`} tick={{ fontSize: 10, fill: '#7da3d3' }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 11, fill: '#1e3a5f' }} axisLine={false} tickLine={false}
                  tickFormatter={v => v.length > 22 ? v.slice(0, 22) + '…' : v} />
                <Tooltip
                  formatter={(v) => [`€${v.toLocaleString('it-IT')}`, 'Revenue']}
                  contentStyle={{ borderRadius: 10, border: 'none', boxShadow: '0 4px 20px rgba(0,0,0,0.12)', fontSize: 12 }}
                />
                <Bar dataKey="revenue_90d" radius={[0, 6, 6, 0]}>
                  {top10.map((d) => (
                    <Cell key={d.id} fill={d.flag === 'danger' ? '#ef4444' : d.flag === 'warning' ? '#f59e0b' : '#2b5fa8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <div className="flex items-center gap-4 mt-2 text-xs text-navy-400">
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded bg-[#2b5fa8]" />Margine OK</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded bg-amber-400" />Borderline</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded bg-red-500" />Fuori target</span>
            </div>
          </div>

          {/* Pie chart */}
          <div className="card">
            <p className="text-sm font-semibold text-navy-700 mb-4">Revenue per categoria</p>
            <ResponsiveContainer width="100%" height={180}>
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={70} innerRadius={40}
                  label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                  labelLine={false}
                >
                  {pieData.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
                </Pie>
                <Tooltip formatter={(v) => [`€${v.toLocaleString('it-IT')}`, 'Revenue']} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>

          {/* Dish table with BOM expansion */}
          <div className="card overflow-hidden p-0">
            <div className="px-5 py-3 border-b border-navy-100 flex items-center justify-between">
              <p className="text-sm font-semibold text-navy-700">Dettaglio piatti · marginalità BOM</p>
              <span className="text-[10px] text-navy-400 flex items-center gap-1">
                <ChevronDown size={11} /> clicca riga per dettaglio BOM
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="bg-navy-50 text-navy-400 font-semibold">
                    <th className="text-left px-4 py-2.5 w-5"></th>
                    <th className="text-left px-3 py-2.5">Piatto</th>
                    <th className="text-right px-3 py-2.5">Prezzo</th>
                    <th className="text-right px-3 py-2.5">Costo BOM</th>
                    <th className="text-right px-3 py-2.5">FC%</th>
                    <th className="text-right px-3 py-2.5">Qty 90gg</th>
                    <th className="text-center px-3 py-2.5">Trend</th>
                  </tr>
                </thead>
                <tbody>
                  {dishes.map((d, i) => {
                    const isOpen = expandedRows.has(d.id)
                    return (
                      <>
                        <tr
                          key={d.id}
                          onClick={() => toggleRow(d.id)}
                          className={`border-t border-navy-50 cursor-pointer hover:bg-navy-50/60 transition-colors ${i % 2 === 0 ? '' : 'bg-white'} ${isOpen ? 'bg-navy-50/50' : ''}`}
                        >
                          <td className="px-3 py-2.5 text-navy-400">
                            {isOpen
                              ? <ChevronDown size={13} className="text-navy-500" />
                              : <ChevronRight size={13} />
                            }
                          </td>
                          <td className="px-3 py-2.5">
                            <div className="flex items-center gap-2">
                              <FlagDot flag={d.flag} />
                              <span className="font-medium text-navy-800">{d.name}</span>
                              <span className="badge badge-gray capitalize">{d.category}</span>
                            </div>
                          </td>
                          <td className="text-right px-3 py-2.5 text-navy-700">€{d.price.toFixed(0)}</td>
                          <td className="text-right px-3 py-2.5 text-navy-600">€{d.total_cost?.toFixed(2)}</td>
                          <td className={`text-right px-3 py-2.5 font-semibold ${d.food_cost_pct > 40 ? 'text-red-600' : d.food_cost_pct > 30 ? 'text-amber-600' : 'text-emerald-600'}`}>
                            {d.food_cost_pct?.toFixed(1)}%
                          </td>
                          <td className="text-right px-3 py-2.5 text-navy-600">{d.qty_90d}</td>
                          <td className="text-center px-3 py-2.5">
                            <div className="flex items-center justify-center gap-1">
                              <TrendIcon pct={d.trend_pct} />
                              <span className={`text-[10px] font-medium ${d.trend_pct > 3 ? 'text-emerald-600' : d.trend_pct < -3 ? 'text-red-600' : 'text-navy-400'}`}>
                                {d.trend_pct > 0 ? '+' : ''}{d.trend_pct?.toFixed(1)}%
                              </span>
                            </div>
                          </td>
                        </tr>
                        {isOpen && <BomRow key={`bom-${d.id}`} dish={d} />}
                      </>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Chat col */}
        <div className="md:col-span-2 flex flex-col sticky top-4" style={{ height: '440px' }}>
          <div className="card flex flex-col h-full gap-0 p-0 overflow-hidden">
            {/* Chat header */}
            <div className="px-5 py-3.5 bg-navy-800 flex items-center gap-3">
              <div className="w-8 h-8 rounded-full bg-gold-400 flex items-center justify-center">
                <Bot size={16} className="text-white" />
              </div>
              <div>
                <p className="text-sm font-semibold text-white">Revenue AI Consultant</p>
                <p className="text-[10px] text-navy-400">GPT-4o · BOM · Web search · Simulazione piatti</p>
              </div>
              <span className="ml-auto w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            </div>

            {/* Messages */}
            <div ref={chatRef} className="flex-1 min-h-0 overflow-y-auto px-4 py-4 space-y-3 bg-white">
              {messages.map((m, i) => (
                <div key={i} className={`flex gap-2.5 ${m.role === 'user' ? 'flex-row-reverse' : ''}`}>
                  <div className={`w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5
                    ${m.role === 'user' ? 'bg-navy-600' : 'bg-gold-400'}`}>
                    {m.role === 'user' ? <User size={13} className="text-white" /> : <Bot size={13} className="text-white" />}
                  </div>
                  <div className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed
                    ${m.role === 'user'
                      ? 'bg-navy-700 text-white rounded-tr-sm'
                      : 'bg-navy-50 text-navy-800 rounded-tl-sm'
                    } ${m.streaming ? 'typing-cursor' : ''}`}
                    dangerouslySetInnerHTML={{ __html: renderMd(m.content || '') }}
                  />
                </div>
              ))}
            </div>

            {/* Input */}
            <div className="border-t border-navy-100 px-3 py-3 bg-white">
              <div className="flex gap-2">
                <input
                  value={input}
                  onChange={e => setInput(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendMessage()}
                  disabled={streaming}
                  placeholder="Es: Simula risotto tartufo nero 18 min…"
                  className="flex-1 bg-navy-50 border border-navy-100 rounded-xl px-3.5 py-2 text-sm text-navy-800
                             placeholder:text-navy-400 focus:outline-none focus:border-navy-400 transition-colors
                             disabled:opacity-60"
                />
                <button
                  onClick={sendMessage}
                  disabled={streaming || !input.trim()}
                  className="btn-primary p-2.5"
                >
                  {streaming
                    ? <RefreshCw size={15} className="animate-spin" />
                    : <Send size={15} />
                  }
                </button>
              </div>
              <div className="flex gap-2 mt-2 flex-wrap">
                {[
                  'Quali piatti hanno FC% più alto?',
                  'Simula nuovo piatto: branzino al sale, 300g branzino, 20 min',
                  'Cerca trend 2025 cucina italiana',
                  'Quali piatti rimuovere?',
                ].map(q => (
                  <button key={q} onClick={() => { setInput(q) }}
                    className="text-[10px] bg-navy-50 hover:bg-navy-100 text-navy-500 px-2.5 py-1 rounded-lg border border-navy-200 transition-colors">
                    {q}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* AI Analysis results */}
      <AnimatePresence>
        {analysis && !analysis.error && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-4"
          >
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-gold-500" />
              <h2 className="text-lg font-bold text-navy-800">Raccomandazioni AI (basate su BOM reale)</h2>
            </div>

            {analysis.insight_generale && (
              <div className="card bg-navy-50 border-navy-200">
                <p className="text-sm font-semibold text-navy-700 mb-1">Insight Generale</p>
                <p className="text-sm text-navy-600 leading-relaxed">{analysis.insight_generale}</p>
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-4">
              {analysis.spingere?.length > 0 && (
                <div className="card border-l-4 border-l-emerald-500">
                  <div className="flex items-center gap-2 mb-3">
                    <ArrowUp size={15} className="text-emerald-500" />
                    <p className="text-sm font-semibold text-navy-700">Da Spingere</p>
                  </div>
                  <div className="space-y-2.5">
                    {analysis.spingere.map((p, i) => (
                      <div key={i} className="bg-emerald-50 rounded-xl p-3">
                        <p className="text-sm font-semibold text-navy-800">{p.nome}</p>
                        <p className="text-xs text-navy-600 mt-0.5">{p.motivo}</p>
                        {p.azione_suggerita && <p className="text-xs text-emerald-700 mt-1 font-medium">→ {p.azione_suggerita}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {analysis.rimuovere?.length > 0 && (
                <div className="card border-l-4 border-l-red-500">
                  <div className="flex items-center gap-2 mb-3">
                    <ArrowDown size={15} className="text-red-500" />
                    <p className="text-sm font-semibold text-navy-700">Da Rimuovere / Ripensare</p>
                  </div>
                  <div className="space-y-2.5">
                    {analysis.rimuovere.map((p, i) => (
                      <div key={i} className="bg-red-50 rounded-xl p-3">
                        <p className="text-sm font-semibold text-navy-800">{p.nome}</p>
                        <p className="text-xs text-navy-600 mt-0.5">{p.motivo}</p>
                        {p.alternativa_suggerita && <p className="text-xs text-red-700 mt-1 font-medium">→ {p.alternativa_suggerita}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {analysis.aggiustare_prezzo?.length > 0 && (
                <div className="card border-l-4 border-l-amber-500">
                  <div className="flex items-center gap-2 mb-3">
                    <TrendingUp size={15} className="text-amber-500" />
                    <p className="text-sm font-semibold text-navy-700">Revisione Prezzi</p>
                  </div>
                  <div className="space-y-2.5">
                    {analysis.aggiustare_prezzo.map((p, i) => (
                      <div key={i} className="bg-amber-50 rounded-xl p-3">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-semibold text-navy-800">{p.nome}</p>
                          <div className="flex items-center gap-1 text-xs">
                            <span className="text-navy-400 line-through">€{p.prezzo_attuale}</span>
                            <span className="text-amber-700 font-bold">→ €{p.prezzo_suggerito}</span>
                          </div>
                        </div>
                        <p className="text-xs text-navy-600 mt-0.5">{p.motivo}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {analysis.sotto_marginalita?.length > 0 && (
                <div className="card border-l-4 border-l-red-400">
                  <div className="flex items-center gap-2 mb-3">
                    <AlertTriangle size={15} className="text-red-500" />
                    <p className="text-sm font-semibold text-navy-700">Sotto Marginalità Target</p>
                  </div>
                  <div className="space-y-2.5">
                    {analysis.sotto_marginalita.map((p, i) => (
                      <div key={i} className="bg-red-50 rounded-xl p-3">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-semibold text-navy-800">{p.nome}</p>
                          <span className="text-xs font-bold text-red-600">{p.food_cost_pct_attuale}% FC</span>
                        </div>
                        <p className="text-xs text-navy-600 mt-0.5">{p.intervento}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
