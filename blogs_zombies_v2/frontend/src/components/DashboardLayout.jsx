import { useState } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard,
  Newspaper,
  FileText,
  Rss,
  Menu,
  Zap,
  ChevronRight,
  ExternalLink,
  Bot,
  Settings,
  TrendingUp,
  Activity,
  Sparkles
} from 'lucide-react'
import { automations } from '../config/automations'
import { NotificationBell, ToastContainer } from './NotificationCenter'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

const navItems = [
  { path: '/dashboard', icon: LayoutDashboard, label: 'Growth Hub', exact: true },
  { path: '/dashboard/automations', icon: Bot, label: 'Automations', exact: true },
]

// Get enabled automations for the sidebar
const enabledAutomations = automations.filter(a => a.enabled && !a.comingSoon)

function Sidebar({ isOpen, onClose }) {
  const location = useLocation()

  const isActive = (path, exact = false) => {
    if (exact) return location.pathname === path
    return location.pathname.startsWith(path)
  }

  return (
    <>
      {/* Mobile Overlay */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/20 backdrop-blur-sm z-40 lg:hidden"
          />
        )}
      </AnimatePresence>

      {/* Sidebar */}
      <aside
        className={`fixed left-0 top-0 bottom-0 w-72 bg-white border-r border-neutral-200 z-50 transition-transform duration-300 lg:translate-x-0 lg:static lg:z-auto ${isOpen ? 'translate-x-0' : '-translate-x-full'}`}
      >
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div className="p-6 border-b border-neutral-100">
            <Link to="/dashboard" className="flex items-center gap-3 group">
              <motion.div
                whileHover={{ scale: 1.05, rotate: -5 }}
                className="w-10 h-10 bg-gradient-to-br from-neutral-900 to-neutral-700 rounded-xl flex items-center justify-center shadow-lg"
              >
                <Zap className="w-5 h-5 text-white" />
              </motion.div>
              <div>
                <h1 className="font-bold text-lg text-black tracking-tight">Growth Hub</h1>
                <p className="text-xs text-neutral-400">Marketing Automation</p>
              </div>
            </Link>
          </div>

          {/* Main Navigation */}
          <nav className="flex-1 p-4 overflow-y-auto">
            <div className="space-y-1 mb-6">
              {navItems.map((item) => {
                const active = isActive(item.path, item.exact)
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    onClick={onClose}
                  >
                    <motion.div
                      whileHover={{ x: 4 }}
                      whileTap={{ scale: 0.98 }}
                      className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-200 ${
                        active
                          ? 'bg-black text-white shadow-lg'
                          : 'text-neutral-600 hover:bg-neutral-100 hover:text-black'
                      }`}
                    >
                      <item.icon size={20} strokeWidth={active ? 2 : 1.5} />
                      <span className="font-medium">{item.label}</span>
                      {active && (
                        <ChevronRight size={16} className="ml-auto" />
                      )}
                    </motion.div>
                  </Link>
                )
              })}
            </div>

            {/* Active Automations */}
            {enabledAutomations.length > 0 && (
              <div>
                <p className="px-4 text-xs font-semibold text-neutral-400 uppercase tracking-wider mb-2">
                  Active Automations
                </p>
                <div className="space-y-1">
                  {enabledAutomations.map((automation) => {
                    const active = isActive(automation.route)
                    return (
                      <Link
                        key={automation.id}
                        to={automation.route}
                        onClick={onClose}
                      >
                        <motion.div
                          whileHover={{ x: 4 }}
                          whileTap={{ scale: 0.98 }}
                          className={`flex items-center gap-3 px-4 py-2.5 rounded-xl transition-all duration-200 ${
                            active
                              ? 'bg-blue-50 text-blue-700'
                              : 'text-neutral-600 hover:bg-neutral-100 hover:text-black'
                          }`}
                        >
                          <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${automation.gradient} flex items-center justify-center`}>
                            <automation.icon size={16} className="text-white" />
                          </div>
                          <span className="font-medium text-sm">{automation.shortName}</span>
                          <span className="ml-auto w-2 h-2 rounded-full bg-emerald-500" />
                        </motion.div>
                      </Link>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Tools Section */}
            <div className="mt-6">
              <p className="px-4 text-xs font-semibold text-neutral-400 uppercase tracking-wider mb-2">
                Tools
              </p>
              <div className="space-y-1">
                <Link to="/function-ideas" onClick={onClose}>
                  <motion.div
                    whileHover={{ x: 4 }}
                    whileTap={{ scale: 0.98 }}
                    className="flex items-center gap-3 px-4 py-2.5 rounded-xl transition-all duration-200 text-neutral-600 hover:bg-gradient-to-r hover:from-purple-50 hover:to-pink-50 hover:text-purple-700"
                  >
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center">
                      <Sparkles size={16} className="text-white" />
                    </div>
                    <span className="font-medium text-sm">Function Ideas</span>
                    <ExternalLink size={14} className="ml-auto text-neutral-400" />
                  </motion.div>
                </Link>
              </div>
            </div>

            {/* Blogs Zombies Sub-nav */}
            {isActive('/dashboard/automations/blogs-zombies') && (
              <div className="mt-4 ml-4 pl-4 border-l border-neutral-200">
                <div className="space-y-1">
                  <Link to="/dashboard/blogs" onClick={onClose}>
                    <motion.div
                      whileHover={{ x: 4 }}
                      className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm ${
                        isActive('/dashboard/blogs') ? 'bg-neutral-100 text-black' : 'text-neutral-500 hover:text-black hover:bg-neutral-50'
                      }`}
                    >
                      <Newspaper size={16} />
                      Blogs
                    </motion.div>
                  </Link>
                  <Link to="/dashboard/articles" onClick={onClose}>
                    <motion.div
                      whileHover={{ x: 4 }}
                      className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm ${
                        isActive('/dashboard/articles') ? 'bg-neutral-100 text-black' : 'text-neutral-500 hover:text-black hover:bg-neutral-50'
                      }`}
                    >
                      <FileText size={16} />
                      Articles
                    </motion.div>
                  </Link>
                  <Link to="/dashboard/events" onClick={onClose}>
                    <motion.div
                      whileHover={{ x: 4 }}
                      className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm ${
                        isActive('/dashboard/events') ? 'bg-neutral-100 text-black' : 'text-neutral-500 hover:text-black hover:bg-neutral-50'
                      }`}
                    >
                      <Rss size={16} />
                      Events
                    </motion.div>
                  </Link>
                  <Link to="/dashboard/automations/blogs-zombies/pipeline" onClick={onClose}>
                    <motion.div
                      whileHover={{ x: 4 }}
                      className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm ${
                        isActive('/dashboard/automations/blogs-zombies/pipeline') ? 'bg-neutral-100 text-black' : 'text-neutral-500 hover:text-black hover:bg-neutral-50'
                      }`}
                    >
                      <Activity size={16} />
                      Pipeline
                    </motion.div>
                  </Link>
                </div>
              </div>
            )}
          </nav>

          {/* Footer */}
          <div className="p-4 border-t border-neutral-100 space-y-2">
            <motion.a
              href="/blog/autopylab.com"
              target="_blank"
              rel="noopener noreferrer"
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="flex items-center justify-center gap-2 w-full py-2.5 px-4 rounded-xl bg-neutral-100 text-neutral-600 hover:bg-neutral-200 hover:text-black transition-all text-sm font-medium"
            >
              <ExternalLink size={16} />
              View Public Blogs
            </motion.a>
          </div>
        </div>
      </aside>
    </>
  )
}

export default function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  return (
    <div className="min-h-screen bg-neutral-50 flex">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Mobile Header */}
        <header className="lg:hidden sticky top-0 z-30 bg-white/80 backdrop-blur-xl border-b border-neutral-200">
          <div className="flex items-center justify-between px-4 py-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="p-2 rounded-xl hover:bg-neutral-100 transition-colors"
            >
              <Menu size={24} />
            </button>
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-gradient-to-br from-neutral-900 to-neutral-700 rounded-lg flex items-center justify-center">
                <Zap className="w-4 h-4 text-white" />
              </div>
              <span className="font-bold text-sm">Growth Hub</span>
            </div>
            <NotificationBell />
          </div>
        </header>

        {/* Desktop notification bell */}
        <div className="hidden lg:flex fixed top-4 right-6 z-40">
          <NotificationBell />
        </div>

        {/* Toast notifications */}
        <ToastContainer />

        {/* Page Content */}
        <main className="flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
