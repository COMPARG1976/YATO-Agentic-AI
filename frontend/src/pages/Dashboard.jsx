import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Mail, TrendingUp, Star, ArrowRight, CheckCircle, AlertTriangle, Clock, Euro } from 'lucide-react'
import { motion } from 'framer-motion'
import axios from 'axios'

const API = import.meta.env.VITE_API_URL || ''

const fadeUp = (delay = 0) => ({
  initial: { opacity: 0, y: 18 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.45, delay, ease: 'easeOut' },
})

export default function Dashboard() {
  const [health, setHealth] = useState(null)
  const [emailCount, setEmailCount] = useState({ pending: 0, total: 0 })
  const [revenue, setRevenue] = useState(null)

  useEffect(() => {
    axios.get(`${API}/api/health`).then(r => setHealth(r.data)).catch(() => {})
    axios.get(`${API}/api/emails`).then(r => {
      const emails = r.data.emails || []
      setEmailCount({ total: emails.length, pending: emails.filter(e => e.status === 'pending').length })
    }).catch(() => {})
    axios.get(`${API}/api/revenue/dashboard`).then(r => setRevenue(r.data.kpis)).catch(() => {})
  }, [])

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      {/* Hero */}
      <motion.div {...fadeUp(0)} className="relative overflow-hidden rounded-3xl bg-navy-800 text-white p-8">
        <div className="absolute inset-0 opacity-10"
          style={{ backgroundImage: 'radial-gradient(circle at 70% 50%, #c8a04b 0%, transparent 60%)' }} />
        <div className="relative z-10 flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Star size={16} className="text-gold-400" fill="#c8a04b" />
              <Star size={16} className="text-gold-400" fill="#c8a04b" />
              <Star size={16} className="text-gold-400" fill="#c8a04b" />
              <Star size={16} className="text-gold-400" fill="#c8a04b" />
            </div>
            <h1 className="text-3xl font-display font-bold mb-1">YATO BEST HOTEL</h1>
            <p className="text-navy-300 text-sm">Piattaforma Agentic AI · Via Montenapoleone 12, Milano</p>
          </div>
          <div className="text-right">
            <p className="text-xs text-navy-400 mb-1">Stato sistema</p>
            {health ? (
              <span className="inline-flex items-center gap-2 bg-emerald-500/20 text-emerald-300 px-3 py-1 rounded-full text-xs font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                AI Online
              </span>
            ) : (
              <span className="inline-flex items-center gap-2 bg-amber-500/20 text-amber-300 px-3 py-1 rounded-full text-xs font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
                Connessione...
              </span>
            )}
          </div>
        </div>
      </motion.div>

      {/* Status cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Email in attesa', value: emailCount.pending, icon: Clock, color: 'text-amber-500', bg: 'bg-amber-50' },
          { label: 'Email totali', value: emailCount.total, icon: Mail, color: 'text-navy-600', bg: 'bg-navy-50' },
          { label: 'Revenue 90gg', value: revenue ? `€${(revenue.total_revenue_90d/1000).toFixed(0)}k` : '—', icon: Euro, color: 'text-emerald-600', bg: 'bg-emerald-50' },
          { label: 'Piatti fuori target', value: revenue?.dishes_under_target ?? '—', icon: AlertTriangle, color: 'text-red-500', bg: 'bg-red-50' },
        ].map((item, i) => (
          <motion.div key={item.label} {...fadeUp(0.1 + i * 0.07)} className="card flex items-center gap-4">
            <div className={`w-10 h-10 rounded-xl ${item.bg} flex items-center justify-center flex-shrink-0`}>
              <item.icon size={18} className={item.color} />
            </div>
            <div>
              <p className="text-xs text-navy-400 font-medium">{item.label}</p>
              <p className="text-xl font-bold text-navy-800">{item.value}</p>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Agent cards */}
      <div className="grid md:grid-cols-2 gap-6">
        <motion.div {...fadeUp(0.35)}>
          <Link to="/email">
            <div className="card group hover:shadow-card-hover transition-shadow duration-200 cursor-pointer border-l-4 border-l-navy-600">
              <div className="flex items-start justify-between mb-4">
                <div className="w-12 h-12 rounded-2xl bg-navy-50 flex items-center justify-center">
                  <Mail size={22} className="text-navy-600" />
                </div>
                <ArrowRight size={18} className="text-navy-300 group-hover:text-navy-600 group-hover:translate-x-1 transition-all duration-150" />
              </div>
              <h2 className="text-lg font-bold text-navy-800 mb-1">Email Agent</h2>
              <p className="text-sm text-navy-500 mb-4">
                Risponde automaticamente alle email ripetitive degli ospiti. Scala solo se necessario.
              </p>
              <div className="flex flex-wrap gap-2">
                {['Check-in/out', 'Parcheggio', 'Allergeni', 'Cancellazioni', 'Fatture'].map(tag => (
                  <span key={tag} className="badge badge-navy">{tag}</span>
                ))}
              </div>
              <div className="mt-4 pt-4 border-t border-navy-50 flex items-center gap-4 text-xs text-navy-500">
                <span className="flex items-center gap-1"><CheckCircle size={12} className="text-emerald-500" /> SMTP reale abilitato</span>
                <span className="flex items-center gap-1"><Clock size={12} className="text-amber-500" /> {emailCount.pending} in attesa</span>
              </div>
            </div>
          </Link>
        </motion.div>

        <motion.div {...fadeUp(0.45)}>
          <Link to="/revenue">
            <div className="card group hover:shadow-card-hover transition-shadow duration-200 cursor-pointer border-l-4 border-l-gold-400">
              <div className="flex items-start justify-between mb-4">
                <div className="w-12 h-12 rounded-2xl bg-gold-50 flex items-center justify-center">
                  <TrendingUp size={22} className="text-gold-500" />
                </div>
                <ArrowRight size={18} className="text-navy-300 group-hover:text-gold-500 group-hover:translate-x-1 transition-all duration-150" />
              </div>
              <h2 className="text-lg font-bold text-navy-800 mb-1">Revenue Agent</h2>
              <p className="text-sm text-navy-500 mb-4">
                Analizza vendite, food cost e marginalità. Chat AI con accesso a Gambero Rosso e trend di mercato.
              </p>
              <div className="flex flex-wrap gap-2">
                {['Food cost', 'Marginalità', 'Prezzi', 'Abbinamenti', 'Chat AI'].map(tag => (
                  <span key={tag} className="badge badge-gray">{tag}</span>
                ))}
              </div>
              <div className="mt-4 pt-4 border-t border-navy-50 flex items-center gap-4 text-xs text-navy-500">
                <span className="flex items-center gap-1"><CheckCircle size={12} className="text-emerald-500" /> Web search attivo</span>
                {revenue && <span className="flex items-center gap-1"><AlertTriangle size={12} className="text-red-500" /> {revenue.dishes_under_target} piatti fuori margine</span>}
              </div>
            </div>
          </Link>
        </motion.div>
      </div>

      {/* Config info */}
      {health && (
        <motion.div {...fadeUp(0.55)} className="card bg-navy-50 border-navy-100">
          <p className="text-xs font-semibold text-navy-500 uppercase tracking-wider mb-3">Configurazione Sistema</p>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { label: 'OpenAI GPT-4o', active: health.openai_configured },
              { label: 'Web Search', active: health.serper_configured },
              { label: 'SMTP Listener', active: true, note: `:${health.smtp_port}` },
              { label: 'WebSocket', active: true },
            ].map(item => (
              <div key={item.label} className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${item.active ? 'bg-emerald-400' : 'bg-red-400'}`} />
                <span className="text-xs text-navy-600 font-medium">{item.label}{item.note ? <span className="text-navy-400 ml-1">{item.note}</span> : ''}</span>
              </div>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  )
}
