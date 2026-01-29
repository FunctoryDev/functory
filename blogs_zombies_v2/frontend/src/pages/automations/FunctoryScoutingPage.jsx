// Functory Scouting Page - Identify & qualify developers with compute-intensive code
import { useState, useEffect, useRef, useCallback } from 'react'
import { motion, useInView, useMotionValue, animate } from 'framer-motion'
import {
  Github, Star, GitFork, TrendingUp, RefreshCw,
  Search, Filter, ExternalLink, Zap, Database, Clock,
  Tag, Code, X, Sparkles, Rocket, Users, Target, Mail,
  Cpu, Box, Eye, Heart, DollarSign, CheckCircle, XCircle,
  MessageSquare, Send, ChevronDown, ChevronRight,
  Brain, Server, Flame, GraduationCap, AlertCircle,
  Terminal, Bug, Copy, CheckCheck
} from 'lucide-react'
import { functoryScoutingApi } from '../../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

// Profile icon mapping
const PROFILE_ICONS = {
  ml_ai_dev: Brain,
  hpc_simulation: Server,
  viral_project: Flame,
  researcher_phd: GraduationCap
}

// Profile color mapping
const PROFILE_COLORS = {
  ml_ai_dev: 'purple',
  hpc_simulation: 'blue',
  viral_project: 'emerald',
  researcher_phd: 'orange'
}

// Status color mapping
const STATUS_COLORS = {
  discovered: 'bg-neutral-100 text-neutral-600',
  qualified: 'bg-blue-100 text-blue-700',
  contacted: 'bg-amber-100 text-amber-700',
  responded: 'bg-emerald-100 text-emerald-700',
  converted: 'bg-green-100 text-green-700',
  rejected: 'bg-red-100 text-red-700'
}

// Animated counter component
function AnimatedCounter({ value, duration = 2, decimals = 0 }) {
  const ref = useRef(null)
  const motionValue = useMotionValue(0)
  const [displayValue, setDisplayValue] = useState(0)
  const isInView = useInView(ref, { once: true })

  useEffect(() => {
    if (isInView) {
      const controls = animate(motionValue, value, {
        duration,
        ease: EASE_OUT_EXPO,
        onUpdate: (latest) => setDisplayValue(decimals > 0 ? latest.toFixed(decimals) : Math.round(latest))
      })
      return controls.stop
    }
  }, [isInView, value, duration, motionValue, decimals])

  return <span ref={ref}>{displayValue}</span>
}

// Stat card component
function StatCard({ title, value, subtitle, icon: Icon, color, index = 0, decimals = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  const colors = {
    blue: 'from-blue-500 to-blue-600',
    green: 'from-emerald-500 to-emerald-600',
    purple: 'from-violet-500 to-violet-600',
    amber: 'from-amber-500 to-amber-600',
    pink: 'from-pink-500 to-pink-600',
    orange: 'from-orange-500 to-orange-600',
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: EASE_OUT_EXPO }}
      whileHover={{ y: -8, transition: { duration: 0.3 } }}
      className="card card-hover p-6 relative overflow-hidden group"
    >
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-50 to-white opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
      <div className="absolute right-2 bottom-2 opacity-[0.03] group-hover:opacity-[0.06] transition-all duration-700 transform group-hover:scale-110 group-hover:-rotate-6">
        <Icon size={120} strokeWidth={1} />
      </div>
      <div className="relative z-10">
        <div className="flex items-start justify-between mb-4">
          <motion.div
            whileHover={{ scale: 1.1, rotate: -5 }}
            className={`w-12 h-12 rounded-2xl bg-gradient-to-br ${colors[color]} flex items-center justify-center shadow-lg`}
          >
            <Icon size={22} className="text-white" strokeWidth={2} />
          </motion.div>
        </div>
        <div className="mt-4">
          <p className="text-sm font-medium text-neutral-500 mb-1">{title}</p>
          <p className="text-3xl font-bold text-black tracking-tight">
            {typeof value === 'number' ? (
              <AnimatedCounter value={value} decimals={decimals} />
            ) : (
              value
            )}
          </p>
          {subtitle && (
            <p className="text-xs text-neutral-400 mt-1">{subtitle}</p>
          )}
        </div>
      </div>
    </motion.div>
  )
}

// Functory Fit Score badge (0-12 scale)
function FunctoryFitBadge({ score }) {
  const getColor = (s) => {
    if (s >= 8) return 'bg-gradient-to-r from-emerald-500 to-green-600 text-white' // Priority
    if (s >= 5) return 'bg-gradient-to-r from-blue-500 to-indigo-600 text-white' // Opportunistic
    return 'bg-neutral-200 text-neutral-600' // Backlog
  }

  const getLabel = (s) => {
    if (s >= 8) return 'Priority'
    if (s >= 5) return 'Opportun.'
    return 'Backlog'
  }

  return (
    <div className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold ${getColor(score)}`}>
      <Target size={12} />
      <span>{score.toFixed(1)}/12</span>
      <span className="opacity-75">({getLabel(score)})</span>
    </div>
  )
}

// Profile badge component
function ProfileBadge({ profileType, confidence }) {
  if (!profileType) return null

  const colorMap = {
    purple: 'bg-purple-100 text-purple-700 border-purple-200',
    blue: 'bg-blue-100 text-blue-700 border-blue-200',
    emerald: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    orange: 'bg-orange-100 text-orange-700 border-orange-200',
  }

  const profileLabels = {
    ml_ai_dev: 'ML/AI Dev',
    hpc_simulation: 'HPC/Simulation',
    viral_project: 'Viral Project',
    researcher_phd: 'Researcher/PhD'
  }

  const Icon = PROFILE_ICONS[profileType] || Target
  const color = PROFILE_COLORS[profileType] || 'blue'

  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-medium border ${colorMap[color]}`}>
      <Icon size={12} />
      {profileLabels[profileType] || profileType}
      {confidence > 0 && <span className="opacity-60">({(confidence * 100).toFixed(0)}%)</span>}
    </span>
  )
}

// Score breakdown component
function ScoreBreakdown({ prospect }) {
  const scores = [
    { label: 'Compute', value: prospect.compute_score, max: 3, icon: Cpu, color: 'purple' },
    { label: 'Friction', value: prospect.friction_score, max: 3, icon: Box, color: 'blue' },
    { label: 'Visibility', value: prospect.visibility_score, max: 2, icon: Eye, color: 'amber' },
    { label: 'Adoption', value: prospect.adoption_score, max: 2, icon: Heart, color: 'pink' },
    { label: 'Monetization', value: prospect.monetization_score, max: 2, icon: DollarSign, color: 'emerald' },
  ]

  return (
    <div className="grid grid-cols-5 gap-2 mt-3">
      {scores.map(({ label, value, max, icon: Icon, color }) => (
        <div key={label} className="text-center">
          <div className={`w-8 h-8 mx-auto mb-1 rounded-lg bg-${color}-100 flex items-center justify-center`}>
            <Icon size={14} className={`text-${color}-600`} />
          </div>
          <div className="text-xs font-semibold">{value.toFixed(1)}/{max}</div>
          <div className="text-[10px] text-neutral-400">{label}</div>
        </div>
      ))}
    </div>
  )
}

// Prospect card component
function ProspectCard({ prospect, index, onStatusChange, onViewDetails }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.03, ease: EASE_OUT_EXPO }}
      className="card p-4 hover:shadow-lg transition-all duration-300"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <a
              href={prospect.github_url}
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-black hover:text-blue-600 transition-colors flex items-center gap-1"
            >
              <Github size={16} />
              {prospect.github_username}
              <ExternalLink size={12} className="text-neutral-300" />
            </a>
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${STATUS_COLORS[prospect.status] || STATUS_COLORS.discovered}`}>
              {prospect.status}
            </span>
          </div>

          {prospect.name && (
            <p className="text-sm text-neutral-600 mb-1">{prospect.name}</p>
          )}

          {prospect.bio && (
            <p className="text-sm text-neutral-500 line-clamp-2 mb-2">{prospect.bio}</p>
          )}

          <div className="flex items-center gap-3 text-sm text-neutral-500 mb-2">
            {prospect.followers > 0 && (
              <span className="flex items-center gap-1">
                <Users size={14} />
                {prospect.followers.toLocaleString()}
              </span>
            )}
            {prospect.company && (
              <span className="flex items-center gap-1">
                <Box size={14} />
                {prospect.company}
              </span>
            )}
            {prospect.location && (
              <span className="flex items-center gap-1 text-xs text-neutral-400">
                {prospect.location}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <ProfileBadge profileType={prospect.profile_type} confidence={prospect.profile_confidence} />
            {prospect.best_repo && (
              <span className="text-xs text-neutral-400">
                Best: <span className="text-neutral-600">{prospect.best_repo}</span>
              </span>
            )}
          </div>

          <ScoreBreakdown prospect={prospect} />
        </div>

        <div className="flex flex-col items-end gap-2">
          <FunctoryFitBadge score={prospect.functory_fit_score} />

          <div className="flex gap-1 mt-2">
            <button
              onClick={() => onViewDetails(prospect)}
              className="p-1.5 rounded-lg hover:bg-neutral-100 text-neutral-500 hover:text-neutral-700 transition-colors"
              title="View details"
            >
              <Eye size={16} />
            </button>
            <button
              onClick={() => onStatusChange(prospect, 'contacted')}
              className="p-1.5 rounded-lg hover:bg-blue-100 text-neutral-500 hover:text-blue-600 transition-colors"
              title="Mark as contacted"
            >
              <Send size={16} />
            </button>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

// Repo card component (for analyzed repos view)
function RepoCard({ repo, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.03, ease: EASE_OUT_EXPO }}
    >
      <motion.a
        href={repo.url}
        target="_blank"
        rel="noopener noreferrer"
        whileHover={{ x: 4 }}
        className="block p-4 rounded-2xl hover:bg-neutral-50 transition-all duration-300 group border border-transparent hover:border-neutral-200"
      >
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="font-semibold text-black truncate group-hover:text-blue-600 transition-colors">
                {repo.full_name}
              </h3>
              <ExternalLink size={14} className="text-neutral-300 group-hover:text-blue-500 shrink-0" />
            </div>
            <p className="text-sm text-neutral-500 line-clamp-2 mb-3">
              {repo.description || 'No description available'}
            </p>

            <div className="flex items-center gap-4 text-sm text-neutral-500 mb-2">
              <span className="flex items-center gap-1">
                <Star size={14} className="text-amber-500" />
                {repo.stars.toLocaleString()}
              </span>
              <span className="flex items-center gap-1">
                <GitFork size={14} className="text-neutral-400" />
                {repo.forks.toLocaleString()}
              </span>
              {repo.language && (
                <span className="flex items-center gap-1">
                  <Code size={14} />
                  {repo.language}
                </span>
              )}
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <ProfileBadge profileType={repo.profile_type} confidence={repo.profile_confidence} />
              {repo.has_cuda && <span className="px-1.5 py-0.5 rounded text-xs bg-green-100 text-green-700">CUDA</span>}
              {repo.has_ml_framework && <span className="px-1.5 py-0.5 rounded text-xs bg-purple-100 text-purple-700">ML</span>}
              {repo.has_dockerfile && <span className="px-1.5 py-0.5 rounded text-xs bg-blue-100 text-blue-700">Docker</span>}
            </div>
          </div>

          <div className="flex flex-col items-end gap-2">
            <FunctoryFitBadge score={repo.functory_fit_score} />
          </div>
        </div>
      </motion.a>
    </motion.div>
  )
}

// Debug Logs Panel Component
function DebugLogsPanel({ logs, onClose }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    const text = JSON.stringify(logs, null, 2)
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="bg-neutral-900 rounded-2xl max-w-4xl w-full max-h-[90vh] overflow-hidden flex flex-col"
      >
        <div className="p-4 border-b border-neutral-700 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-amber-500/20 flex items-center justify-center">
              <Terminal size={20} className="text-amber-500" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-white">Debug Logs</h2>
              <p className="text-sm text-neutral-400">Scan execution details</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleCopy}
              className="p-2 rounded-lg hover:bg-neutral-800 text-neutral-400 hover:text-white transition-colors"
              title="Copy logs"
            >
              {copied ? <CheckCheck size={18} className="text-green-500" /> : <Copy size={18} />}
            </button>
            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-neutral-800 text-neutral-400 hover:text-white transition-colors"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {logs.map((log, index) => (
            <div key={index} className="space-y-2">
              <div className="flex items-center gap-2 text-sm">
                <span className="text-neutral-500">{new Date(log.timestamp).toLocaleTimeString()}</span>
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                  log.type === 'error' ? 'bg-red-500/20 text-red-400' :
                  log.type === 'success' ? 'bg-green-500/20 text-green-400' :
                  log.type === 'info' ? 'bg-blue-500/20 text-blue-400' :
                  'bg-neutral-700 text-neutral-300'
                }`}>
                  {log.type?.toUpperCase() || 'LOG'}
                </span>
                <span className="text-white font-medium">{log.action}</span>
              </div>

              {log.request && (
                <div className="ml-4 p-3 bg-neutral-800 rounded-lg">
                  <div className="text-xs text-neutral-500 mb-1">Request</div>
                  <div className="text-sm text-blue-400 font-mono">
                    {log.request.method} {log.request.url}
                  </div>
                  {log.request.params && (
                    <pre className="text-xs text-neutral-400 mt-1 overflow-x-auto">
                      {JSON.stringify(log.request.params, null, 2)}
                    </pre>
                  )}
                </div>
              )}

              {log.response && (
                <div className="ml-4 p-3 bg-neutral-800 rounded-lg">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs text-neutral-500">Response</span>
                    <span className={`text-xs font-medium ${
                      log.response.status >= 200 && log.response.status < 300 ? 'text-green-400' :
                      log.response.status >= 400 ? 'text-red-400' : 'text-amber-400'
                    }`}>
                      {log.response.status}
                    </span>
                  </div>
                  <pre className="text-xs text-neutral-300 overflow-x-auto whitespace-pre-wrap max-h-60">
                    {typeof log.response.data === 'string'
                      ? log.response.data
                      : JSON.stringify(log.response.data, null, 2)}
                  </pre>
                </div>
              )}

              {log.error && (
                <div className="ml-4 p-3 bg-red-900/30 rounded-lg border border-red-800">
                  <div className="text-xs text-red-400 mb-1">Error</div>
                  <pre className="text-xs text-red-300 overflow-x-auto whitespace-pre-wrap">
                    {typeof log.error === 'string' ? log.error : JSON.stringify(log.error, null, 2)}
                  </pre>
                </div>
              )}

              {log.output && (
                <div className="ml-4 p-3 bg-neutral-800 rounded-lg">
                  <div className="text-xs text-neutral-500 mb-1">Output</div>
                  <pre className="text-xs text-green-300 overflow-x-auto whitespace-pre-wrap max-h-60">
                    {log.output}
                  </pre>
                </div>
              )}
            </div>
          ))}

          {logs.length === 0 && (
            <div className="text-center py-8 text-neutral-500">
              <Terminal size={48} className="mx-auto mb-4 opacity-50" />
              <p>No logs yet. Run a scan to see debug information.</p>
            </div>
          )}
        </div>
      </motion.div>
    </div>
  )
}

// Main page component
export default function FunctoryScoutingPage() {
  const [stats, setStats] = useState(null)
  const [prospects, setProspects] = useState([])
  const [repos, setRepos] = useState([])
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const [error, setError] = useState(null)

  // Filters
  const [view, setView] = useState('prospects') // prospects | repos
  const [category, setCategory] = useState('') // priority | opportunistic | backlog
  const [profileType, setProfileType] = useState('')
  const [status, setStatus] = useState('')
  const [searchTerm, setSearchTerm] = useState('')

  // Modal state
  const [selectedProspect, setSelectedProspect] = useState(null)

  // Debug logs state
  const [debugLogs, setDebugLogs] = useState([])
  const [showDebugPanel, setShowDebugPanel] = useState(false)

  // Helper to add a debug log
  const addDebugLog = useCallback((log) => {
    setDebugLogs(prev => [...prev, { ...log, timestamp: new Date().toISOString() }])
  }, [])

  // Fetch data
  const fetchData = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const [statsRes, prospectsRes, reposRes] = await Promise.all([
        functoryScoutingApi.getStats(),
        functoryScoutingApi.getProspects({
          category: category || undefined,
          profile_type: profileType || undefined,
          status: status || undefined,
          search: searchTerm || undefined,
          limit: 100
        }),
        functoryScoutingApi.getRepos({
          category: category || undefined,
          profile_type: profileType || undefined,
          search: searchTerm || undefined,
          limit: 100
        })
      ])

      setStats(statsRes.data)
      setProspects(prospectsRes.data)
      setRepos(reposRes.data)
    } catch (err) {
      console.error('Error fetching data:', err)
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [category, profileType, status, searchTerm])

  useEffect(() => {
    fetchData()
  }, [fetchData])

  // Handle scan with detailed logging
  const handleScan = async (deep = true) => {
    const scanType = deep ? 'Deep Scan' : 'Quick Scan'

    // Clear previous logs for this scan
    addDebugLog({
      type: 'info',
      action: `Starting ${scanType}`,
      request: {
        method: 'POST',
        url: '/functory-scouting/scan',
        params: { deep, queries: null }
      }
    })

    try {
      setScanning(true)
      setError(null)

      const response = await functoryScoutingApi.triggerScan(null, deep)

      addDebugLog({
        type: response.data?.success ? 'success' : 'error',
        action: `${scanType} completed`,
        response: {
          status: response.status,
          data: response.data
        },
        output: response.data?.output || null,
        error: response.data?.error || null
      })

      // Check if scan was successful
      if (response.data?.success) {
        addDebugLog({
          type: 'info',
          action: 'Refreshing data...'
        })
        // Refresh data after scan
        setTimeout(fetchData, 2000)
      } else {
        // Show error message
        const errorMsg = response.data?.error || 'Scan failed with unknown error'
        setError(errorMsg)
      }

    } catch (err) {
      console.error('Error triggering scan:', err)

      addDebugLog({
        type: 'error',
        action: `${scanType} failed`,
        error: err.response?.data || err.message,
        response: err.response ? {
          status: err.response.status,
          data: err.response.data
        } : null
      })

      setError(err.response?.data?.detail || err.message)
    } finally {
      setScanning(false)
    }
  }

  // Handle status change
  const handleStatusChange = async (prospect, newStatus) => {
    try {
      await functoryScoutingApi.updateProspectStatus(prospect.github_username, newStatus)
      fetchData()
    } catch (err) {
      console.error('Error updating status:', err)
    }
  }

  // Handle view details
  const handleViewDetails = (prospect) => {
    setSelectedProspect(prospect)
  }

  if (loading && !stats) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-center">
          <RefreshCw className="w-8 h-8 text-neutral-400 animate-spin mx-auto mb-4" />
          <p className="text-neutral-500">Loading Functory Scouting...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* Header */}
      <header className="bg-white border-b border-neutral-200 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <motion.div
                whileHover={{ scale: 1.1, rotate: -5 }}
                className="w-12 h-12 rounded-2xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center shadow-lg"
              >
                <Target size={24} className="text-white" />
              </motion.div>
              <div>
                <h1 className="text-xl font-bold text-black">Functory Scouting</h1>
                <p className="text-sm text-neutral-500">Identify developers with compute-intensive code</p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => setShowDebugPanel(true)}
                className={`p-2 rounded-lg transition-colors ${
                  debugLogs.length > 0
                    ? 'bg-amber-100 text-amber-700 hover:bg-amber-200'
                    : 'bg-neutral-100 text-neutral-500 hover:bg-neutral-200'
                }`}
                title="View debug logs"
              >
                <Bug size={18} />
                {debugLogs.length > 0 && (
                  <span className="ml-1 text-xs font-medium">{debugLogs.length}</span>
                )}
              </button>
              <button
                onClick={() => handleScan(false)}
                disabled={scanning}
                className="btn btn-secondary flex items-center gap-2"
              >
                <Zap size={16} />
                Quick Scan
              </button>
              <button
                onClick={() => handleScan(true)}
                disabled={scanning}
                className="btn btn-primary flex items-center gap-2"
              >
                {scanning ? (
                  <RefreshCw size={16} className="animate-spin" />
                ) : (
                  <RefreshCw size={16} />
                )}
                {scanning ? 'Scanning...' : 'Deep Scan'}
              </button>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {error && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-6 p-4 rounded-xl bg-red-50 border border-red-200 flex items-center gap-3 text-red-700"
          >
            <AlertCircle size={20} />
            <span>{error}</span>
            <button onClick={() => setError(null)} className="ml-auto">
              <X size={16} />
            </button>
          </motion.div>
        )}

        {/* Stats Grid */}
        {stats && (
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4 mb-8">
            <StatCard
              title="Total Prospects"
              value={stats.prospects?.total || 0}
              icon={Users}
              color="blue"
              index={0}
            />
            <StatCard
              title="Priority (8-12)"
              value={stats.prospects?.priority || 0}
              subtitle="Contact first"
              icon={Target}
              color="green"
              index={1}
            />
            <StatCard
              title="Opportunistic (5-7)"
              value={stats.prospects?.opportunistic || 0}
              subtitle="Good candidates"
              icon={TrendingUp}
              color="amber"
              index={2}
            />
            <StatCard
              title="Contacted"
              value={stats.prospects?.contacted || 0}
              icon={Send}
              color="purple"
              index={3}
            />
            <StatCard
              title="Converted"
              value={stats.prospects?.converted || 0}
              icon={CheckCircle}
              color="green"
              index={4}
            />
            <StatCard
              title="Repos Analyzed"
              value={stats.repos?.total || 0}
              subtitle={`Avg score: ${stats.repos?.average_score || 0}`}
              icon={Database}
              color="pink"
              index={5}
            />
          </div>
        )}

        {/* Filters */}
        <div className="bg-white rounded-2xl border border-neutral-200 p-4 mb-6">
          <div className="flex flex-wrap items-center gap-4">
            {/* View toggle */}
            <div className="flex rounded-lg border border-neutral-200 overflow-hidden">
              <button
                onClick={() => setView('prospects')}
                className={`px-4 py-2 text-sm font-medium transition-colors ${
                  view === 'prospects' ? 'bg-neutral-900 text-white' : 'bg-white text-neutral-600 hover:bg-neutral-50'
                }`}
              >
                <Users size={16} className="inline mr-1" />
                Prospects
              </button>
              <button
                onClick={() => setView('repos')}
                className={`px-4 py-2 text-sm font-medium transition-colors ${
                  view === 'repos' ? 'bg-neutral-900 text-white' : 'bg-white text-neutral-600 hover:bg-neutral-50'
                }`}
              >
                <Github size={16} className="inline mr-1" />
                Repos
              </button>
            </div>

            {/* Category filter */}
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="px-3 py-2 rounded-lg border border-neutral-200 text-sm"
            >
              <option value="">All Categories</option>
              <option value="priority">Priority (8-12)</option>
              <option value="opportunistic">Opportunistic (5-7)</option>
              <option value="backlog">Backlog (0-4)</option>
            </select>

            {/* Profile type filter */}
            <select
              value={profileType}
              onChange={(e) => setProfileType(e.target.value)}
              className="px-3 py-2 rounded-lg border border-neutral-200 text-sm"
            >
              <option value="">All Profiles</option>
              <option value="ml_ai_dev">ML/AI Dev</option>
              <option value="hpc_simulation">HPC/Simulation</option>
              <option value="viral_project">Viral Project</option>
              <option value="researcher_phd">Researcher/PhD</option>
            </select>

            {/* Status filter (prospects only) */}
            {view === 'prospects' && (
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="px-3 py-2 rounded-lg border border-neutral-200 text-sm"
              >
                <option value="">All Statuses</option>
                <option value="discovered">Discovered</option>
                <option value="qualified">Qualified</option>
                <option value="contacted">Contacted</option>
                <option value="responded">Responded</option>
                <option value="converted">Converted</option>
                <option value="rejected">Rejected</option>
              </select>
            )}

            {/* Search */}
            <div className="flex-1 min-w-[200px]">
              <div className="relative">
                <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
                <input
                  type="text"
                  placeholder="Search..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full pl-9 pr-4 py-2 rounded-lg border border-neutral-200 text-sm"
                />
              </div>
            </div>

            {/* Refresh */}
            <button
              onClick={fetchData}
              disabled={loading}
              className="p-2 rounded-lg hover:bg-neutral-100 text-neutral-500"
            >
              <RefreshCw size={18} className={loading ? 'animate-spin' : ''} />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="space-y-4">
          {view === 'prospects' ? (
            <>
              {prospects.length === 0 ? (
                <div className="text-center py-12 text-neutral-500">
                  <Users size={48} className="mx-auto mb-4 opacity-50" />
                  <p>No prospects found. Run a scan to discover developers!</p>
                </div>
              ) : (
                prospects.map((prospect, index) => (
                  <ProspectCard
                    key={prospect.id}
                    prospect={prospect}
                    index={index}
                    onStatusChange={handleStatusChange}
                    onViewDetails={handleViewDetails}
                  />
                ))
              )}
            </>
          ) : (
            <>
              {repos.length === 0 ? (
                <div className="text-center py-12 text-neutral-500">
                  <Github size={48} className="mx-auto mb-4 opacity-50" />
                  <p>No repos analyzed. Run a scan to discover repos!</p>
                </div>
              ) : (
                repos.map((repo, index) => (
                  <RepoCard
                    key={repo.id}
                    repo={repo}
                    index={index}
                  />
                ))
              )}
            </>
          )}
        </div>

        {/* Profile Distribution */}
        {stats?.prospects?.profile_distribution && Object.keys(stats.prospects.profile_distribution).length > 0 && (
          <div className="mt-8 bg-white rounded-2xl border border-neutral-200 p-6">
            <h3 className="text-lg font-semibold text-black mb-4">Profile Distribution</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {Object.entries(stats.prospects.profile_distribution).map(([profile, count]) => {
                const Icon = PROFILE_ICONS[profile] || Target
                const color = PROFILE_COLORS[profile] || 'blue'
                const labels = {
                  ml_ai_dev: 'ML/AI Dev',
                  hpc_simulation: 'HPC/Simulation',
                  viral_project: 'Viral Project',
                  researcher_phd: 'Researcher/PhD'
                }

                return (
                  <div key={profile} className="flex items-center gap-3 p-3 rounded-xl bg-neutral-50">
                    <div className={`w-10 h-10 rounded-lg bg-${color}-100 flex items-center justify-center`}>
                      <Icon size={18} className={`text-${color}-600`} />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-black">{labels[profile] || profile}</p>
                      <p className="text-lg font-bold text-black">{count}</p>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Scoring Guide */}
        <div className="mt-8 bg-white rounded-2xl border border-neutral-200 p-6">
          <h3 className="text-lg font-semibold text-black mb-4">Functory Fit Score Guide</h3>
          <div className="grid md:grid-cols-5 gap-4 text-sm">
            <div className="p-3 rounded-xl bg-purple-50 border border-purple-200">
              <div className="flex items-center gap-2 mb-2">
                <Cpu size={16} className="text-purple-600" />
                <span className="font-semibold text-purple-700">Compute (+3)</span>
              </div>
              <p className="text-purple-600 text-xs">PyTorch, TensorFlow, CUDA, GPU, ML models</p>
            </div>
            <div className="p-3 rounded-xl bg-blue-50 border border-blue-200">
              <div className="flex items-center gap-2 mb-2">
                <Box size={16} className="text-blue-600" />
                <span className="font-semibold text-blue-700">Friction (+3)</span>
              </div>
              <p className="text-blue-600 text-xs">Complex deps, Docker, native extensions</p>
            </div>
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200">
              <div className="flex items-center gap-2 mb-2">
                <Eye size={16} className="text-amber-600" />
                <span className="font-semibold text-amber-700">Visibility (+2)</span>
              </div>
              <p className="text-amber-600 text-xs">Trending, high stars, HF Space</p>
            </div>
            <div className="p-3 rounded-xl bg-pink-50 border border-pink-200">
              <div className="flex items-center gap-2 mb-2">
                <Heart size={16} className="text-pink-600" />
                <span className="font-semibold text-pink-700">Adoption (+2)</span>
              </div>
              <p className="text-pink-600 text-xs">How to run?, Colab links, pretrained</p>
            </div>
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
              <div className="flex items-center gap-2 mb-2">
                <DollarSign size={16} className="text-emerald-600" />
                <span className="font-semibold text-emerald-700">Monetization (+2)</span>
              </div>
              <p className="text-emerald-600 text-xs">Sponsors, commercial license, pro</p>
            </div>
          </div>
          <div className="mt-4 flex gap-4 text-xs">
            <span className="px-3 py-1 rounded-full bg-emerald-100 text-emerald-700 font-medium">8-12: Priority - Contact First</span>
            <span className="px-3 py-1 rounded-full bg-blue-100 text-blue-700 font-medium">5-7: Opportunistic - Good Candidates</span>
            <span className="px-3 py-1 rounded-full bg-neutral-100 text-neutral-600 font-medium">0-4: Backlog - Keep Monitoring</span>
          </div>
        </div>
      </main>

      {/* Prospect Detail Modal */}
      {selectedProspect && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="bg-white rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto"
          >
            <div className="p-6 border-b border-neutral-200">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-xl bg-neutral-100 flex items-center justify-center">
                    <Github size={24} />
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-black">{selectedProspect.github_username}</h2>
                    {selectedProspect.name && (
                      <p className="text-sm text-neutral-500">{selectedProspect.name}</p>
                    )}
                  </div>
                </div>
                <button
                  onClick={() => setSelectedProspect(null)}
                  className="p-2 rounded-lg hover:bg-neutral-100"
                >
                  <X size={20} />
                </button>
              </div>
            </div>

            <div className="p-6">
              <div className="flex items-center gap-4 mb-6">
                <FunctoryFitBadge score={selectedProspect.functory_fit_score} />
                <ProfileBadge profileType={selectedProspect.profile_type} confidence={selectedProspect.profile_confidence} />
                <span className={`px-2 py-1 rounded text-xs font-medium ${STATUS_COLORS[selectedProspect.status]}`}>
                  {selectedProspect.status}
                </span>
              </div>

              {selectedProspect.bio && (
                <p className="text-neutral-600 mb-4">{selectedProspect.bio}</p>
              )}

              <div className="grid grid-cols-2 gap-4 mb-6">
                {selectedProspect.email && (
                  <div className="flex items-center gap-2 text-sm">
                    <Mail size={16} className="text-neutral-400" />
                    <a href={`mailto:${selectedProspect.email}`} className="text-blue-600 hover:underline">
                      {selectedProspect.email}
                    </a>
                  </div>
                )}
                {selectedProspect.twitter_username && (
                  <div className="flex items-center gap-2 text-sm">
                    <span className="text-neutral-400">@</span>
                    <a
                      href={`https://twitter.com/${selectedProspect.twitter_username}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-600 hover:underline"
                    >
                      {selectedProspect.twitter_username}
                    </a>
                  </div>
                )}
                {selectedProspect.company && (
                  <div className="flex items-center gap-2 text-sm text-neutral-600">
                    <Box size={16} className="text-neutral-400" />
                    {selectedProspect.company}
                  </div>
                )}
                {selectedProspect.location && (
                  <div className="flex items-center gap-2 text-sm text-neutral-600">
                    {selectedProspect.location}
                  </div>
                )}
              </div>

              <h4 className="font-semibold text-black mb-3">Score Breakdown</h4>
              <ScoreBreakdown prospect={selectedProspect} />

              {selectedProspect.repos_analyzed?.length > 0 && (
                <div className="mt-6">
                  <h4 className="font-semibold text-black mb-3">Analyzed Repos</h4>
                  <div className="space-y-2">
                    {selectedProspect.repos_analyzed.map((repo) => (
                      <a
                        key={repo}
                        href={`https://github.com/${repo}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block p-2 rounded-lg bg-neutral-50 hover:bg-neutral-100 text-sm text-blue-600 hover:underline"
                      >
                        {repo}
                      </a>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-6 flex gap-3">
                <a
                  href={selectedProspect.github_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary flex items-center gap-2"
                >
                  <Github size={16} />
                  View on GitHub
                </a>
                <button
                  onClick={() => {
                    handleStatusChange(selectedProspect, 'contacted')
                    setSelectedProspect(null)
                  }}
                  className="btn btn-primary flex items-center gap-2"
                >
                  <Send size={16} />
                  Mark as Contacted
                </button>
              </div>
            </div>
          </motion.div>
        </div>
      )}

      {/* Debug Logs Panel */}
      {showDebugPanel && (
        <DebugLogsPanel
          logs={debugLogs}
          onClose={() => setShowDebugPanel(false)}
        />
      )}
    </div>
  )
}
