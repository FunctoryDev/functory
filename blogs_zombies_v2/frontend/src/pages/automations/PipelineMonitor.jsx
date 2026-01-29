import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ArrowLeft, Play, Pause, RefreshCw, Terminal, Clock,
  CheckCircle, AlertCircle, Loader2, ChevronDown, ChevronRight,
  Globe, FileText, Zap, CheckSquare, Newspaper, Settings,
  Download, Trash2, Filter, Search
} from 'lucide-react'
import { dashboardApi } from '../../utils/api'
import { notify } from '../../stores/notificationStore'

const EASE_OUT = [0.16, 1, 0.3, 1]

// Pipeline stages configuration
const pipelineStages = [
  {
    id: 'scraping',
    name: 'Scraping',
    description: 'Collecting data from sources',
    icon: Globe,
    color: 'blue',
    sources: ['Hacker News', 'GitHub Trending', 'GitHub Releases', 'Product Hunt', 'Reddit', 'Stack Overflow', 'RSS Feeds']
  },
  {
    id: 'classification',
    name: 'Classification',
    description: 'AI categorization of events',
    icon: FileText,
    color: 'purple',
  },
  {
    id: 'generation',
    name: 'Generation',
    description: 'Creating article content',
    icon: Zap,
    color: 'pink',
  },
  {
    id: 'validation',
    name: 'Validation',
    description: 'SEO & quality checks',
    icon: CheckSquare,
    color: 'amber',
  },
  {
    id: 'publication',
    name: 'Publication',
    description: 'Publishing to blogs',
    icon: Newspaper,
    color: 'emerald',
  },
]

// Log entry component
function LogEntry({ log, index }) {
  const levelColors = {
    info: 'text-blue-500 bg-blue-50',
    success: 'text-emerald-500 bg-emerald-50',
    warning: 'text-amber-500 bg-amber-50',
    error: 'text-red-500 bg-red-50',
    debug: 'text-neutral-400 bg-neutral-50',
  }

  const levelIcons = {
    info: '●',
    success: '✓',
    warning: '⚠',
    error: '✕',
    debug: '○',
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, delay: index * 0.02 }}
      className="flex items-start gap-3 py-2 px-3 hover:bg-neutral-50 rounded-lg font-mono text-sm"
    >
      <span className="text-neutral-400 text-xs w-20 flex-shrink-0">
        {new Date(log.timestamp).toLocaleTimeString()}
      </span>
      <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${levelColors[log.level]}`}>
        {levelIcons[log.level]} {log.level.toUpperCase()}
      </span>
      <span className="text-neutral-400">[{log.stage}]</span>
      <span className={log.level === 'error' ? 'text-red-600' : 'text-neutral-700'}>
        {log.message}
      </span>
    </motion.div>
  )
}

// Pipeline stage card
function PipelineStageCard({ stage, status, stats, isExpanded, onToggle, logs }) {
  const Icon = stage.icon

  const statusConfig = {
    idle: { color: 'neutral', icon: Clock, label: 'Idle' },
    running: { color: 'blue', icon: Loader2, label: 'Running', animate: true },
    completed: { color: 'emerald', icon: CheckCircle, label: 'Completed' },
    error: { color: 'red', icon: AlertCircle, label: 'Error' },
  }

  const config = statusConfig[status] || statusConfig.idle
  const StatusIcon = config.icon

  const colorClasses = {
    blue: 'from-blue-500 to-blue-600 bg-blue-50 text-blue-600 border-blue-200',
    purple: 'from-purple-500 to-purple-600 bg-purple-50 text-purple-600 border-purple-200',
    pink: 'from-pink-500 to-pink-600 bg-pink-50 text-pink-600 border-pink-200',
    amber: 'from-amber-500 to-amber-600 bg-amber-50 text-amber-600 border-amber-200',
    emerald: 'from-emerald-500 to-emerald-600 bg-emerald-50 text-emerald-600 border-emerald-200',
    neutral: 'from-neutral-400 to-neutral-500 bg-neutral-50 text-neutral-500 border-neutral-200',
    red: 'from-red-500 to-red-600 bg-red-50 text-red-500 border-red-200',
  }

  const stageLogs = logs.filter(l => l.stage === stage.id)

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white rounded-xl border border-neutral-200 overflow-hidden"
    >
      {/* Header */}
      <button
        onClick={onToggle}
        className="w-full flex items-center gap-4 p-4 hover:bg-neutral-50 transition-colors"
      >
        <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colorClasses[stage.color]} flex items-center justify-center`}>
          <Icon size={22} className="text-white" />
        </div>

        <div className="flex-1 text-left">
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-neutral-900">{stage.name}</h3>
            <span className={`flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${colorClasses[config.color]}`}>
              <StatusIcon size={12} className={config.animate ? 'animate-spin' : ''} />
              {config.label}
            </span>
          </div>
          <p className="text-sm text-neutral-500">{stage.description}</p>
        </div>

        {stats && (
          <div className="text-right mr-4">
            <div className="text-2xl font-bold text-neutral-900">{stats.count || 0}</div>
            <div className="text-xs text-neutral-500">{stats.label || 'items'}</div>
          </div>
        )}

        <ChevronDown
          size={20}
          className={`text-neutral-400 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
        />
      </button>

      {/* Expanded content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3 }}
            className="border-t border-neutral-100"
          >
            {/* Stage details */}
            {stage.sources && (
              <div className="p-4 bg-neutral-50 border-b border-neutral-100">
                <p className="text-xs font-semibold text-neutral-500 uppercase mb-2">Data Sources</p>
                <div className="flex flex-wrap gap-2">
                  {stage.sources.map((source) => (
                    <span
                      key={source}
                      className="px-2 py-1 bg-white border border-neutral-200 rounded-lg text-xs text-neutral-600"
                    >
                      {source}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Logs */}
            <div className="p-4">
              <div className="flex items-center justify-between mb-3">
                <p className="text-xs font-semibold text-neutral-500 uppercase">
                  Logs ({stageLogs.length})
                </p>
                {stageLogs.length > 0 && (
                  <button className="text-xs text-blue-600 hover:underline">
                    Download logs
                  </button>
                )}
              </div>
              <div className="bg-neutral-900 rounded-lg p-3 max-h-48 overflow-y-auto">
                {stageLogs.length === 0 ? (
                  <p className="text-neutral-500 text-sm text-center py-4">No logs yet</p>
                ) : (
                  <div className="space-y-1">
                    {stageLogs.map((log, i) => (
                      <div key={i} className="font-mono text-xs">
                        <span className="text-neutral-500">
                          {new Date(log.timestamp).toLocaleTimeString()}
                        </span>
                        <span className={`ml-2 ${
                          log.level === 'error' ? 'text-red-400' :
                          log.level === 'success' ? 'text-emerald-400' :
                          log.level === 'warning' ? 'text-amber-400' :
                          'text-neutral-300'
                        }`}>
                          {log.message}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}

// Execution history item
function ExecutionHistoryItem({ execution }) {
  const statusColors = {
    completed: 'bg-emerald-100 text-emerald-700',
    failed: 'bg-red-100 text-red-700',
    running: 'bg-blue-100 text-blue-700',
  }

  return (
    <div className="flex items-center gap-4 p-3 hover:bg-neutral-50 rounded-lg transition-colors">
      <div className={`px-2 py-1 rounded-full text-xs font-medium ${statusColors[execution.status]}`}>
        {execution.status}
      </div>
      <div className="flex-1">
        <p className="text-sm font-medium text-neutral-900">
          {new Date(execution.startedAt).toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
          })}
        </p>
        <p className="text-xs text-neutral-500">
          {execution.articlesGenerated} articles • {execution.duration}
        </p>
      </div>
      <ChevronRight size={16} className="text-neutral-400" />
    </div>
  )
}

export default function PipelineMonitor() {
  const [pipelineStatus, setPipelineStatus] = useState('idle') // idle, running, completed, error
  const [expandedStages, setExpandedStages] = useState(['scraping'])
  const [logs, setLogs] = useState([])
  const [stageStatuses, setStageStatuses] = useState({})
  const [isRunning, setIsRunning] = useState(false)
  const [stats, setStats] = useState(null)
  const logsEndRef = useRef(null)

  // Mock execution history
  const [executionHistory] = useState([
    { id: 1, status: 'completed', startedAt: new Date(Date.now() - 3600000).toISOString(), articlesGenerated: 5, duration: '12m 34s' },
    { id: 2, status: 'completed', startedAt: new Date(Date.now() - 7200000).toISOString(), articlesGenerated: 3, duration: '8m 12s' },
    { id: 3, status: 'failed', startedAt: new Date(Date.now() - 14400000).toISOString(), articlesGenerated: 0, duration: '2m 45s' },
  ])

  useEffect(() => {
    loadStats()
  }, [])

  const loadStats = async () => {
    try {
      const res = await dashboardApi.getStats()
      setStats(res.data)
    } catch (error) {
      console.error('Failed to load stats:', error)
    }
  }

  const toggleStage = (stageId) => {
    setExpandedStages(prev =>
      prev.includes(stageId)
        ? prev.filter(id => id !== stageId)
        : [...prev, stageId]
    )
  }

  const addLog = (stage, level, message) => {
    const newLog = {
      id: Date.now(),
      timestamp: new Date().toISOString(),
      stage,
      level,
      message,
    }
    setLogs(prev => [...prev, newLog])
  }

  const runPipeline = async () => {
    setIsRunning(true)
    setPipelineStatus('running')
    setLogs([])

    // Simulate pipeline execution
    const stages = ['scraping', 'classification', 'generation', 'validation', 'publication']

    for (const stage of stages) {
      setStageStatuses(prev => ({ ...prev, [stage]: 'running' }))
      setExpandedStages([stage])
      addLog(stage, 'info', `Starting ${stage}...`)

      // Notify
      notify.pipeline(stage, 'running', `${stage.charAt(0).toUpperCase() + stage.slice(1)} stage started`)

      try {
        if (stage === 'scraping') {
          const res = await dashboardApi.triggerScrape()
          addLog(stage, 'success', `Scraped ${res.data?.count || 0} events`)
        } else {
          // Simulate other stages
          await new Promise(resolve => setTimeout(resolve, 2000))
          addLog(stage, 'success', `${stage} completed successfully`)
        }

        setStageStatuses(prev => ({ ...prev, [stage]: 'completed' }))
        notify.pipeline(stage, 'completed', `${stage.charAt(0).toUpperCase() + stage.slice(1)} completed`)
      } catch (error) {
        addLog(stage, 'error', `Error: ${error.message}`)
        setStageStatuses(prev => ({ ...prev, [stage]: 'error' }))
        notify.error(`Pipeline Error`, `${stage} stage failed: ${error.message}`)
        setPipelineStatus('error')
        setIsRunning(false)
        return
      }
    }

    setPipelineStatus('completed')
    setIsRunning(false)
    notify.success('Pipeline Complete', 'All stages executed successfully')
    loadStats()
  }

  const getStageStats = (stageId) => {
    if (!stats) return null
    switch (stageId) {
      case 'scraping':
        return { count: stats.events?.total || 0, label: 'events' }
      case 'classification':
        return { count: stats.events?.classified || 0, label: 'classified' }
      case 'generation':
        return { count: stats.articles?.total || 0, label: 'articles' }
      case 'validation':
        return { count: stats.articles?.validated || 0, label: 'validated' }
      case 'publication':
        return { count: stats.articles?.published || 0, label: 'published' }
      default:
        return null
    }
  }

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* Header */}
      <div className="bg-white border-b border-neutral-200">
        <div className="max-w-7xl mx-auto px-6 py-6">
          <div className="flex items-center gap-4">
            <Link
              to="/dashboard/automations/blogs-zombies"
              className="p-2 hover:bg-neutral-100 rounded-lg transition-colors"
            >
              <ArrowLeft size={20} className="text-neutral-500" />
            </Link>
            <div className="flex-1">
              <h1 className="text-2xl font-bold text-neutral-900">Pipeline Monitor</h1>
              <p className="text-neutral-500 text-sm">Real-time execution logs and status</p>
            </div>
            <div className="flex items-center gap-2">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={runPipeline}
                disabled={isRunning}
                className={`flex items-center gap-2 px-5 py-2.5 rounded-xl font-medium transition-colors ${
                  isRunning
                    ? 'bg-neutral-100 text-neutral-400 cursor-not-allowed'
                    : 'bg-blue-500 text-white hover:bg-blue-600'
                }`}
              >
                {isRunning ? (
                  <>
                    <Loader2 size={18} className="animate-spin" />
                    Running...
                  </>
                ) : (
                  <>
                    <Play size={18} />
                    Run Pipeline
                  </>
                )}
              </motion.button>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Pipeline Stages */}
          <div className="lg:col-span-2 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-neutral-900">Pipeline Stages</h2>
              <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium ${
                pipelineStatus === 'running' ? 'bg-blue-100 text-blue-700' :
                pipelineStatus === 'completed' ? 'bg-emerald-100 text-emerald-700' :
                pipelineStatus === 'error' ? 'bg-red-100 text-red-700' :
                'bg-neutral-100 text-neutral-600'
              }`}>
                {pipelineStatus === 'running' && <Loader2 size={14} className="animate-spin" />}
                {pipelineStatus === 'completed' && <CheckCircle size={14} />}
                {pipelineStatus === 'error' && <AlertCircle size={14} />}
                {pipelineStatus === 'idle' && <Clock size={14} />}
                {pipelineStatus.charAt(0).toUpperCase() + pipelineStatus.slice(1)}
              </div>
            </div>

            {pipelineStages.map((stage) => (
              <PipelineStageCard
                key={stage.id}
                stage={stage}
                status={stageStatuses[stage.id] || 'idle'}
                stats={getStageStats(stage.id)}
                isExpanded={expandedStages.includes(stage.id)}
                onToggle={() => toggleStage(stage.id)}
                logs={logs}
              />
            ))}
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {/* Quick Stats */}
            <div className="bg-white rounded-xl border border-neutral-200 p-5">
              <h3 className="font-semibold text-neutral-900 mb-4">Today's Stats</h3>
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-neutral-500">Events Scraped</span>
                  <span className="font-semibold text-neutral-900">{stats?.events?.today || 0}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-neutral-500">Articles Generated</span>
                  <span className="font-semibold text-neutral-900">{stats?.articles?.today || 0}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-neutral-500">Published</span>
                  <span className="font-semibold text-emerald-600">{stats?.articles?.publishedToday || 0}</span>
                </div>
              </div>
            </div>

            {/* Execution History */}
            <div className="bg-white rounded-xl border border-neutral-200 p-5">
              <h3 className="font-semibold text-neutral-900 mb-4">Recent Executions</h3>
              <div className="space-y-1">
                {executionHistory.map((execution) => (
                  <ExecutionHistoryItem key={execution.id} execution={execution} />
                ))}
              </div>
            </div>

            {/* Live Logs */}
            <div className="bg-white rounded-xl border border-neutral-200 overflow-hidden">
              <div className="flex items-center justify-between p-4 border-b border-neutral-100">
                <h3 className="font-semibold text-neutral-900 flex items-center gap-2">
                  <Terminal size={16} />
                  Live Logs
                </h3>
                <span className="text-xs text-neutral-500">{logs.length} entries</span>
              </div>
              <div className="bg-neutral-900 p-3 h-64 overflow-y-auto font-mono text-xs">
                {logs.length === 0 ? (
                  <p className="text-neutral-500 text-center py-8">
                    Run the pipeline to see logs...
                  </p>
                ) : (
                  logs.map((log, i) => (
                    <div key={log.id} className="py-0.5">
                      <span className="text-neutral-500">
                        {new Date(log.timestamp).toLocaleTimeString()}
                      </span>
                      <span className={`ml-2 ${
                        log.level === 'error' ? 'text-red-400' :
                        log.level === 'success' ? 'text-emerald-400' :
                        log.level === 'warning' ? 'text-amber-400' :
                        'text-neutral-300'
                      }`}>
                        [{log.stage}] {log.message}
                      </span>
                    </div>
                  ))
                )}
                <div ref={logsEndRef} />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
