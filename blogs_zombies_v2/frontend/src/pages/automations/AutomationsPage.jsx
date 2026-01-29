import { useState, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView } from 'framer-motion'
import {
  ArrowLeft, Plus, ArrowRight, Settings, Play, Pause,
  Search, Filter, Grid, List
} from 'lucide-react'
import { automations, categories } from '../../config/automations'

const EASE_OUT = [0.16, 1, 0.3, 1]

// Automation Card
function AutomationCard({ automation, index, viewMode }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true })
  const [status, setStatus] = useState(automation.enabled && !automation.comingSoon ? 'running' : 'idle')

  const colorClasses = {
    blue: 'from-blue-500 to-blue-600 shadow-blue-500/20 bg-blue-50 text-blue-600',
    purple: 'from-purple-500 to-purple-600 shadow-purple-500/20 bg-purple-50 text-purple-600',
    green: 'from-emerald-500 to-emerald-600 shadow-emerald-500/20 bg-emerald-50 text-emerald-600',
    pink: 'from-pink-500 to-pink-600 shadow-pink-500/20 bg-pink-50 text-pink-600',
    amber: 'from-amber-500 to-orange-500 shadow-amber-500/20 bg-amber-50 text-amber-600',
  }

  const statusColors = {
    running: 'bg-emerald-100 text-emerald-700',
    paused: 'bg-amber-100 text-amber-700',
    idle: 'bg-neutral-100 text-neutral-500',
  }

  if (viewMode === 'list') {
    return (
      <motion.div
        ref={ref}
        initial={{ opacity: 0, x: -20 }}
        animate={isInView ? { opacity: 1, x: 0 } : {}}
        transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT }}
        className={`bg-white rounded-xl border border-neutral-200 p-4 hover:shadow-lg transition-all ${automation.comingSoon ? 'opacity-60' : ''}`}
      >
        <div className="flex items-center gap-4">
          <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colorClasses[automation.color]} shadow-lg flex items-center justify-center flex-shrink-0`}>
            <automation.icon size={22} className="text-white" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <h3 className="font-semibold text-neutral-900">{automation.name}</h3>
              {automation.comingSoon && (
                <span className="px-2 py-0.5 bg-neutral-900 text-white text-xs font-medium rounded-full">
                  Soon
                </span>
              )}
            </div>
            <p className="text-sm text-neutral-500 truncate">{automation.description}</p>
          </div>
          <span className={`px-3 py-1 text-xs font-medium rounded-full ${statusColors[status]}`}>
            {status === 'running' ? 'Running' : status === 'paused' ? 'Paused' : 'Idle'}
          </span>
          {!automation.comingSoon && (
            <Link
              to={automation.route}
              className="flex items-center gap-1 px-4 py-2 bg-neutral-900 text-white text-sm font-medium rounded-lg hover:bg-neutral-800 transition-colors"
            >
              Open
              <ArrowRight size={14} />
            </Link>
          )}
        </div>
      </motion.div>
    )
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: EASE_OUT }}
    >
      <div className={`relative bg-white rounded-2xl border border-neutral-200 p-6 hover:shadow-xl transition-all duration-300 h-full flex flex-col ${automation.comingSoon ? 'opacity-60' : ''}`}>
        {automation.comingSoon && (
          <div className="absolute top-4 right-4 px-3 py-1 bg-neutral-900 text-white text-xs font-medium rounded-full">
            Coming Soon
          </div>
        )}

        <div className="flex items-start gap-4 mb-4">
          <div className={`w-14 h-14 rounded-2xl bg-gradient-to-br ${colorClasses[automation.color]} shadow-lg flex items-center justify-center flex-shrink-0`}>
            <automation.icon size={26} className="text-white" />
          </div>
          <div className="flex-1">
            <h3 className="text-lg font-bold text-neutral-900 mb-1">{automation.name}</h3>
            <p className="text-sm text-neutral-500 leading-relaxed">{automation.description}</p>
          </div>
        </div>

        {automation.features && (
          <div className="mb-4 flex-1">
            <ul className="space-y-1">
              {automation.features.slice(0, 3).map((feature, i) => (
                <li key={i} className="flex items-center gap-2 text-sm text-neutral-600">
                  <span className={`w-1.5 h-1.5 rounded-full ${colorClasses[automation.color].split(' ')[2]}`} />
                  {feature}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="flex items-center justify-between pt-4 border-t border-neutral-100 mt-auto">
          <span className={`px-3 py-1 text-xs font-medium rounded-full ${statusColors[status]}`}>
            {status === 'running' ? 'Running' : status === 'paused' ? 'Paused' : 'Idle'}
          </span>

          {!automation.comingSoon && (
            <div className="flex items-center gap-2">
              <Link
                to={automation.route}
                className="flex items-center gap-1 px-4 py-2 bg-neutral-900 text-white text-sm font-medium rounded-lg hover:bg-neutral-800 transition-colors"
              >
                Open
                <ArrowRight size={14} />
              </Link>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  )
}

export default function AutomationsPage() {
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('all')
  const [viewMode, setViewMode] = useState('grid')

  const filteredAutomations = automations.filter(a => {
    const matchesSearch = a.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          a.description.toLowerCase().includes(searchQuery.toLowerCase())
    const matchesCategory = selectedCategory === 'all' || a.category === selectedCategory
    return matchesSearch && matchesCategory
  })

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* Header */}
      <div className="bg-white border-b border-neutral-200">
        <div className="max-w-7xl mx-auto px-6 py-6">
          <div className="flex items-center gap-4 mb-4">
            <Link
              to="/dashboard"
              className="p-2 hover:bg-neutral-100 rounded-lg transition-colors"
            >
              <ArrowLeft size={20} className="text-neutral-500" />
            </Link>
            <div>
              <h1 className="text-2xl font-bold text-neutral-900">Automations</h1>
              <p className="text-neutral-500 text-sm">Manage your growth marketing workflows</p>
            </div>
          </div>

          {/* Filters */}
          <div className="flex items-center gap-4 mt-6">
            <div className="relative flex-1 max-w-md">
              <Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
              <input
                type="text"
                placeholder="Search automations..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-neutral-100 border-0 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div className="flex items-center gap-2 bg-neutral-100 rounded-xl p-1">
              <button
                onClick={() => setSelectedCategory('all')}
                className={`px-3 py-1.5 text-sm font-medium rounded-lg transition-colors ${
                  selectedCategory === 'all' ? 'bg-white shadow text-neutral-900' : 'text-neutral-500 hover:text-neutral-700'
                }`}
              >
                All
              </button>
              {categories.map(cat => (
                <button
                  key={cat.id}
                  onClick={() => setSelectedCategory(cat.id)}
                  className={`px-3 py-1.5 text-sm font-medium rounded-lg transition-colors ${
                    selectedCategory === cat.id ? 'bg-white shadow text-neutral-900' : 'text-neutral-500 hover:text-neutral-700'
                  }`}
                >
                  {cat.name}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-1 bg-neutral-100 rounded-xl p-1">
              <button
                onClick={() => setViewMode('grid')}
                className={`p-2 rounded-lg transition-colors ${viewMode === 'grid' ? 'bg-white shadow' : ''}`}
              >
                <Grid size={18} className={viewMode === 'grid' ? 'text-neutral-900' : 'text-neutral-400'} />
              </button>
              <button
                onClick={() => setViewMode('list')}
                className={`p-2 rounded-lg transition-colors ${viewMode === 'list' ? 'bg-white shadow' : ''}`}
              >
                <List size={18} className={viewMode === 'list' ? 'text-neutral-900' : 'text-neutral-400'} />
              </button>
            </div>

            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="flex items-center gap-2 px-4 py-2.5 bg-neutral-900 text-white text-sm font-medium rounded-xl hover:bg-neutral-800 transition-colors"
            >
              <Plus size={16} />
              New Automation
            </motion.button>
          </div>
        </div>
      </div>

      {/* Automations Grid/List */}
      <div className="max-w-7xl mx-auto px-6 py-8">
        {viewMode === 'grid' ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredAutomations.map((automation, index) => (
              <AutomationCard
                key={automation.id}
                automation={automation}
                index={index}
                viewMode={viewMode}
              />
            ))}
          </div>
        ) : (
          <div className="space-y-3">
            {filteredAutomations.map((automation, index) => (
              <AutomationCard
                key={automation.id}
                automation={automation}
                index={index}
                viewMode={viewMode}
              />
            ))}
          </div>
        )}

        {filteredAutomations.length === 0 && (
          <div className="text-center py-16">
            <Search size={48} className="mx-auto mb-4 text-neutral-300" />
            <p className="text-neutral-500">No automations found</p>
          </div>
        )}
      </div>
    </div>
  )
}
