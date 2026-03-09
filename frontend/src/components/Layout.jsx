import { useState } from 'react'
import { Outlet, NavLink, useLocation } from 'react-router-dom'
import { LayoutDashboard, Mail, TrendingUp, ChevronLeft, ChevronRight, Wifi, Star } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'

const NAV = [
  { to: '/',        label: 'Dashboard',     icon: LayoutDashboard, exact: true },
  { to: '/email',   label: 'Email Agent',   icon: Mail },
  { to: '/revenue', label: 'Revenue Agent', icon: TrendingUp },
]

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false)

  return (
    <div className="flex h-screen overflow-hidden bg-cream">
      {/* ── Sidebar ── */}
      <motion.aside
        animate={{ width: collapsed ? 72 : 240 }}
        transition={{ duration: 0.25, ease: 'easeInOut' }}
        className="relative flex flex-col bg-navy-800 text-white overflow-hidden flex-shrink-0 z-10"
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-4 py-5 border-b border-navy-700">
          <div className="w-9 h-9 rounded-xl bg-gold-400 flex items-center justify-center flex-shrink-0">
            <Star size={18} className="text-white" fill="white" />
          </div>
          <AnimatePresence>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                transition={{ duration: 0.15 }}
                className="overflow-hidden"
              >
                <p className="font-display text-sm font-bold leading-tight text-white">YATO</p>
                <p className="text-[10px] text-navy-300 tracking-widest uppercase">Best Hotel</p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Nav */}
        <nav className="flex-1 py-4 space-y-1 px-2">
          {NAV.map(({ to, label, icon: Icon, exact }) => (
            <NavLink
              key={to}
              to={to}
              end={exact}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150
                 ${isActive
                   ? 'bg-gold-400 text-white shadow-md'
                   : 'text-navy-300 hover:text-white hover:bg-navy-700'}`
              }
            >
              <Icon size={18} className="flex-shrink-0" />
              <AnimatePresence>
                {!collapsed && (
                  <motion.span
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.12 }}
                    className="whitespace-nowrap overflow-hidden"
                  >
                    {label}
                  </motion.span>
                )}
              </AnimatePresence>
            </NavLink>
          ))}
        </nav>

        {/* Status footer */}
        <div className="border-t border-navy-700 px-4 py-3">
          <AnimatePresence>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex items-center gap-2 text-xs text-navy-400"
              >
                <Wifi size={13} />
                <span>AI Online</span>
                <span className="ml-auto w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Collapse toggle */}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="absolute -right-3 top-16 w-6 h-6 rounded-full bg-navy-700 border border-navy-600
                     flex items-center justify-center text-navy-300 hover:text-white hover:bg-navy-600
                     transition-colors shadow-md z-20"
        >
          {collapsed ? <ChevronRight size={12} /> : <ChevronLeft size={12} />}
        </button>
      </motion.aside>

      {/* ── Main content ── */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top bar */}
        <header className="bg-white border-b border-navy-100 px-6 py-3.5 flex items-center justify-between flex-shrink-0">
          <Breadcrumb />
          <div className="flex items-center gap-3">
            <span className="text-xs text-navy-400">Ristorante YATO · Milano</span>
            <div className="w-8 h-8 rounded-full bg-gold-400 flex items-center justify-center text-white text-xs font-bold">
              MF
            </div>
          </div>
        </header>

        {/* Page */}
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

function Breadcrumb() {
  const loc = useLocation()
  const labels = { '/': 'Dashboard', '/email': 'Email Agent', '/revenue': 'Revenue Agent' }
  return (
    <div className="flex items-center gap-2 text-sm">
      <span className="text-navy-400">YATO</span>
      <span className="text-navy-200">/</span>
      <span className="font-semibold text-navy-700">{labels[loc.pathname] ?? 'Pagina'}</span>
    </div>
  )
}
