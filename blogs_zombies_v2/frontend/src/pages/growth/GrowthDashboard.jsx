import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView } from 'framer-motion'
import {
  Zap, TrendingUp, Bot, Newspaper, Mail, Share2,
  BarChart3, ArrowRight, Play, Pause, Settings,
  CheckCircle, Clock, AlertCircle, Plus, Sparkles
} from 'lucide-react'

const EASE_OUT = [0.16, 1, 0.3, 1]

// Automation status colors
const statusConfig = {
  running: { color: 'emerald', icon: Play, label: 'Running' },
  paused: { color: 'amber', icon: Pause, label: 'Paused' },
  error: { color: 'red', icon: AlertCircle, label: 'Error' },
  idle: { color: 'gray', icon: Clock, label: 'Idle' },
}

// Available automations (extensible)
const automationTypes = [
  {
    id: 'blogs-zombies',
    name: 'Blogs Zombies',
    description: 'AI-powered blog content generation across 10 niche sites',
    icon: Newspaper,
    color: 'blue',
    route: '/dashboard/automations/blogs-zombies',
    stats: { articles: 0, blogs: 10, today: 0 }
  },
  {
    id: 'email-sequences',
    name: 'Email Sequences',
    description: 'Automated cold outreach and nurture campaigns',
    icon: Mail,
    color: 'purple',
    route: '/dashboard/automations/email-sequences',
    stats: { sent: 0, opened: 0, replied: 0 },
    comingSoon: true
  },
  {
    id: 'social-autopilot',
    name: 'Social Autopilot',
    description: 'Cross-platform content repurposing and scheduling',
    icon: Share2,
    color: 'pink',
    route: '/dashboard/automations/social-autopilot',
    stats: { posts: 0, engagement: 0 },
    comingSoon: true
  },
  {
    id: 'lead-scoring',
    name: 'Lead Scoring',
    description: 'AI-powered lead qualification and routing',
    icon: TrendingUp,
    color: 'green',
    route: '/dashboard/automations/lead-scoring',
    stats: { leads: 0, qualified: 0 },
    comingSoon: true
  },
]

// Stat Card Component
function StatCard({ icon: Icon, label, value, change, color = 'blue' }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true })

  const colorClasses = {
    blue: 'from-blue-500 to-blue-600',
    purple: 'from-purple-500 to-purple-600',
    green: 'from-emerald-500 to-emerald-600',
    pink: 'from-pink-500 to-pink-600',
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, ease: EASE_OUT }}
      className="bg-white rounded-2xl border border-neutral-200 p-6 hover:shadow-lg transition-shadow"
    >
      <div className="flex items-start justify-between mb-4">
        <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colorClasses[color]} flex items-center justify-center`}>
          <Icon size={22} className="text-white" />
        </div>
        {change !== undefined && (
          <span className={`text-sm font-medium ${change >= 0 ? 'text-emerald-600' : 'text-red-500'}`}>
            {change >= 0 ? '+' : ''}{change}%
          </span>
        )}
      </div>
      <p className="text-3xl font-bold text-neutral-900 mb-1">{value}</p>
      <p className="text-sm text-neutral-500">{label}</p>
    </motion.div>
  )
}

// Automation Card Component
function AutomationCard({ automation, index, onToggle }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true })
  const [status, setStatus] = useState(automation.comingSoon ? 'idle' : 'running')

  const colorClasses = {
    blue: 'from-blue-500 to-blue-600 shadow-blue-500/20',
    purple: 'from-purple-500 to-purple-600 shadow-purple-500/20',
    green: 'from-emerald-500 to-emerald-600 shadow-emerald-500/20',
    pink: 'from-pink-500 to-pink-600 shadow-pink-500/20',
  }

  const statusColors = {
    running: 'bg-emerald-100 text-emerald-700',
    paused: 'bg-amber-100 text-amber-700',
    error: 'bg-red-100 text-red-700',
    idle: 'bg-neutral-100 text-neutral-500',
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: EASE_OUT }}
    >
      <div className={`relative bg-white rounded-2xl border border-neutral-200 p-6 hover:shadow-xl transition-all duration-300 ${automation.comingSoon ? 'opacity-60' : ''}`}>
        {/* Coming Soon Badge */}
        {automation.comingSoon && (
          <div className="absolute top-4 right-4 px-3 py-1 bg-neutral-900 text-white text-xs font-medium rounded-full">
            Coming Soon
          </div>
        )}

        {/* Header */}
        <div className="flex items-start gap-4 mb-4">
          <div className={`w-14 h-14 rounded-2xl bg-gradient-to-br ${colorClasses[automation.color]} shadow-lg ${colorClasses[automation.color].split(' ')[2]} flex items-center justify-center`}>
            <automation.icon size={26} className="text-white" />
          </div>
          <div className="flex-1">
            <h3 className="text-lg font-bold text-neutral-900 mb-1">{automation.name}</h3>
            <p className="text-sm text-neutral-500 leading-relaxed">{automation.description}</p>
          </div>
        </div>

        {/* Status & Actions */}
        <div className="flex items-center justify-between pt-4 border-t border-neutral-100">
          <div className="flex items-center gap-3">
            <span className={`px-3 py-1 text-xs font-medium rounded-full ${statusColors[status]}`}>
              {statusConfig[status].label}
            </span>
            {!automation.comingSoon && status === 'running' && (
              <span className="flex items-center gap-1 text-xs text-neutral-400">
                <span className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse" />
                Active
              </span>
            )}
          </div>

          {!automation.comingSoon && (
            <div className="flex items-center gap-2">
              <Link
                to={automation.route}
                className="p-2 hover:bg-neutral-100 rounded-lg transition-colors"
              >
                <Settings size={18} className="text-neutral-400" />
              </Link>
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

// Quick Action Card
function QuickActionCard({ icon: Icon, title, description, onClick, color = 'blue' }) {
  const colorClasses = {
    blue: 'group-hover:bg-blue-50 group-hover:border-blue-200',
    purple: 'group-hover:bg-purple-50 group-hover:border-purple-200',
    green: 'group-hover:bg-emerald-50 group-hover:border-emerald-200',
  }

  const iconColors = {
    blue: 'group-hover:text-blue-600',
    purple: 'group-hover:text-purple-600',
    green: 'group-hover:text-emerald-600',
  }

  return (
    <motion.button
      whileHover={{ y: -4 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className={`group w-full p-5 bg-white rounded-xl border border-neutral-200 text-left transition-all ${colorClasses[color]}`}
    >
      <Icon size={24} className={`mb-3 text-neutral-400 transition-colors ${iconColors[color]}`} />
      <h4 className="font-semibold text-neutral-900 mb-1">{title}</h4>
      <p className="text-sm text-neutral-500">{description}</p>
    </motion.button>
  )
}

export default function GrowthDashboard() {
  const [stats, setStats] = useState({
    totalAutomations: 4,
    activeAutomations: 1,
    articlesGenerated: 0,
    totalReach: 0,
  })

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* Header */}
      <div className="bg-white border-b border-neutral-200">
        <div className="max-w-7xl mx-auto px-6 py-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
          >
            <div className="flex items-center gap-3 mb-2">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-neutral-900 to-neutral-700 flex items-center justify-center">
                <Zap size={20} className="text-white" />
              </div>
              <h1 className="text-3xl font-bold text-neutral-900">Growth Hub</h1>
            </div>
            <p className="text-neutral-500 ml-13">Your marketing automation command center</p>
          </motion.div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-10">
          <StatCard
            icon={Bot}
            label="Active Automations"
            value={stats.activeAutomations}
            color="blue"
          />
          <StatCard
            icon={Newspaper}
            label="Articles Generated"
            value={stats.articlesGenerated}
            change={12}
            color="purple"
          />
          <StatCard
            icon={TrendingUp}
            label="Total Reach"
            value={stats.totalReach.toLocaleString()}
            change={8}
            color="green"
          />
          <StatCard
            icon={BarChart3}
            label="Conversion Rate"
            value="2.4%"
            change={0.3}
            color="pink"
          />
        </div>

        {/* Automations Section */}
        <div className="mb-10">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-xl font-bold text-neutral-900 mb-1">Automations</h2>
              <p className="text-sm text-neutral-500">Manage your growth marketing workflows</p>
            </div>
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="flex items-center gap-2 px-4 py-2 bg-neutral-900 text-white text-sm font-medium rounded-xl hover:bg-neutral-800 transition-colors"
            >
              <Plus size={16} />
              New Automation
            </motion.button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {automationTypes.map((automation, index) => (
              <AutomationCard
                key={automation.id}
                automation={automation}
                index={index}
              />
            ))}
          </div>
        </div>

        {/* Quick Actions */}
        <div>
          <h2 className="text-xl font-bold text-neutral-900 mb-6">Quick Actions</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <QuickActionCard
              icon={Sparkles}
              title="Generate Content"
              description="Create new blog articles with AI"
              color="blue"
            />
            <QuickActionCard
              icon={Mail}
              title="Send Campaign"
              description="Launch an email sequence"
              color="purple"
            />
            <QuickActionCard
              icon={BarChart3}
              title="View Analytics"
              description="Check performance metrics"
              color="green"
            />
          </div>
        </div>
      </div>
    </div>
  )
}
