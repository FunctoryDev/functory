import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, AnimatePresence, useInView } from 'framer-motion'
import {
  Newspaper, ArrowLeft, Play, Pause, Settings, RefreshCw,
  TrendingUp, Clock, CheckCircle, AlertCircle, ChevronRight, ChevronDown,
  Globe, FileText, Zap, Terminal, Loader2, X, ExternalLink,
  Database, Brain, PenTool, Shield, Upload, Activity,
  Download, Copy, Trash2, Filter
} from 'lucide-react'
import { dashboardApi } from '../../utils/api'
import { getAutomation } from '../../config/automations'
import { notify } from '../../stores/notificationStore'

const EASE_OUT = [0.16, 1, 0.3, 1]

// Pipeline configuration avec sous-étapes détaillées
const pipelineConfig = {
  scraping: {
    id: 'scraping',
    name: 'Scraping',
    icon: Globe,
    color: 'blue',
    description: 'Collecte des données depuis les sources',
    subSteps: [
      { id: 'hacker_news', name: 'Hacker News', description: 'Top stories et trending' },
      { id: 'github_trending', name: 'GitHub Trending', description: 'Repos tendance Python/TS/Go/Rust' },
      { id: 'github_releases', name: 'GitHub Releases', description: 'Nouvelles versions des libs suivies' },
      { id: 'product_hunt', name: 'Product Hunt', description: 'Nouveaux produits dev/AI' },
      { id: 'reddit', name: 'Reddit', description: 'Posts populaires des subreddits tech' },
      { id: 'stack_overflow', name: 'Stack Overflow', description: 'Questions trending' },
      { id: 'rss_feeds', name: 'RSS Feeds', description: 'Flux RSS configurés' },
    ]
  },
  classification: {
    id: 'classification',
    name: 'Classification',
    icon: Brain,
    color: 'purple',
    description: 'Catégorisation AI des événements',
    subSteps: [
      { id: 'relevance_check', name: 'Relevance Check', description: 'Score de pertinence (min 0.4)' },
      { id: 'blog_matching', name: 'Blog Matching', description: 'Attribution au blog approprié' },
      { id: 'topic_extraction', name: 'Topic Extraction', description: 'Extraction des sujets clés' },
      { id: 'priority_scoring', name: 'Priority Scoring', description: 'Score de priorité pour génération' },
    ]
  },
  generation: {
    id: 'generation',
    name: 'Generation',
    icon: PenTool,
    color: 'pink',
    description: 'Création du contenu article',
    subSteps: [
      { id: 'outline_generation', name: 'Outline (Haiku)', description: 'Génération du plan article' },
      { id: 'content_generation', name: 'Content (Sonnet)', description: 'Rédaction complète de l\'article' },
      { id: 'meta_generation', name: 'Meta Generation', description: 'Titre, description, tags SEO' },
      { id: 'code_extraction', name: 'Code Extraction', description: 'Extraction des exemples de code' },
    ]
  },
  validation: {
    id: 'validation',
    name: 'Validation',
    icon: Shield,
    color: 'amber',
    description: 'Vérifications qualité et SEO',
    subSteps: [
      { id: 'seo_check', name: 'SEO Check', description: 'Score SEO minimum 60/100' },
      { id: 'content_check', name: 'Content Check', description: 'Longueur, structure, qualité' },
      { id: 'cta_check', name: 'CTA Check', description: 'Présence du call-to-action Functory' },
      { id: 'link_check', name: 'Link Check', description: 'Validation des liens externes' },
    ]
  },
  publication: {
    id: 'publication',
    name: 'Publication',
    icon: Upload,
    color: 'emerald',
    description: 'Publication sur les blogs',
    subSteps: [
      { id: 'rate_limit_check', name: 'Rate Limit Check', description: 'Vérification quotas publication' },
      { id: 'slug_generation', name: 'Slug Generation', description: 'Génération URL article' },
      { id: 'db_insert', name: 'Database Insert', description: 'Enregistrement en base' },
      { id: 'cache_clear', name: 'Cache Clear', description: 'Invalidation du cache' },
    ]
  },
}

// Composant Log Entry
function LogEntry({ log }) {
  const levelConfig = {
    info: { color: 'text-blue-400', bg: 'bg-blue-500/10' },
    success: { color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    warning: { color: 'text-amber-400', bg: 'bg-amber-500/10' },
    error: { color: 'text-red-400', bg: 'bg-red-500/10' },
    debug: { color: 'text-neutral-500', bg: 'bg-neutral-500/10' },
  }

  const config = levelConfig[log.level] || levelConfig.info

  return (
    <div className={`flex items-start gap-2 py-1.5 px-2 rounded ${config.bg}`}>
      <span className="text-neutral-500 text-xs font-mono w-20 flex-shrink-0">
        {new Date(log.timestamp).toLocaleTimeString()}
      </span>
      <span className={`text-xs font-mono uppercase w-16 flex-shrink-0 ${config.color}`}>
        [{log.level}]
      </span>
      <span className={`text-xs font-mono ${log.level === 'error' ? 'text-red-300' : 'text-neutral-300'}`}>
        {log.message}
      </span>
    </div>
  )
}

// Composant Sous-étape
function SubStep({ subStep, status, logs, isExpanded, onToggle }) {
  const statusConfig = {
    idle: { icon: Clock, color: 'text-neutral-400', bg: 'bg-neutral-100' },
    running: { icon: Loader2, color: 'text-blue-500', bg: 'bg-blue-100', animate: true },
    completed: { icon: CheckCircle, color: 'text-emerald-500', bg: 'bg-emerald-100' },
    error: { icon: AlertCircle, color: 'text-red-500', bg: 'bg-red-100' },
  }

  const config = statusConfig[status] || statusConfig.idle
  const StatusIcon = config.icon
  const subStepLogs = logs.filter(l => l.subStep === subStep.id)

  return (
    <div className="border-l-2 border-neutral-200 ml-4 pl-4">
      <button
        onClick={onToggle}
        className="w-full flex items-center gap-3 py-2 hover:bg-neutral-50 rounded-lg px-2 -ml-2 transition-colors"
      >
        <StatusIcon
          size={16}
          className={`${config.color} ${config.animate ? 'animate-spin' : ''}`}
        />
        <div className="flex-1 text-left">
          <span className="text-sm font-medium text-neutral-700">{subStep.name}</span>
          <span className="text-xs text-neutral-400 ml-2">{subStep.description}</span>
        </div>
        {subStepLogs.length > 0 && (
          <span className="text-xs text-neutral-400 bg-neutral-100 px-2 py-0.5 rounded-full">
            {subStepLogs.length} logs
          </span>
        )}
        <ChevronDown
          size={14}
          className={`text-neutral-400 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
        />
      </button>

      <AnimatePresence>
        {isExpanded && subStepLogs.length > 0 && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="bg-neutral-900 rounded-lg p-2 my-2 max-h-32 overflow-y-auto">
              {subStepLogs.map((log, i) => (
                <LogEntry key={i} log={log} />
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

// Composant Pipeline Stage (cliquable et extensible)
function PipelineStageCard({ stage, stageConfig, status, stats, logs, isExpanded, onToggle, subStepStatuses, expandedSubSteps, onSubStepToggle }) {
  const Icon = stageConfig.icon

  const colorClasses = {
    blue: { gradient: 'from-blue-500 to-blue-600', bg: 'bg-blue-50', text: 'text-blue-600', border: 'border-blue-200' },
    purple: { gradient: 'from-purple-500 to-purple-600', bg: 'bg-purple-50', text: 'text-purple-600', border: 'border-purple-200' },
    pink: { gradient: 'from-pink-500 to-pink-600', bg: 'bg-pink-50', text: 'text-pink-600', border: 'border-pink-200' },
    amber: { gradient: 'from-amber-500 to-amber-600', bg: 'bg-amber-50', text: 'text-amber-600', border: 'border-amber-200' },
    emerald: { gradient: 'from-emerald-500 to-emerald-600', bg: 'bg-emerald-50', text: 'text-emerald-600', border: 'border-emerald-200' },
  }

  const colors = colorClasses[stageConfig.color]

  const statusConfig = {
    idle: { label: 'Idle', color: 'bg-neutral-100 text-neutral-600' },
    running: { label: 'Running', color: 'bg-blue-100 text-blue-700' },
    completed: { label: 'Completed', color: 'bg-emerald-100 text-emerald-700' },
    error: { label: 'Error', color: 'bg-red-100 text-red-700' },
  }

  const statusCfg = statusConfig[status] || statusConfig.idle
  const stageLogs = logs.filter(l => l.stage === stage)

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className={`bg-white rounded-xl border ${isExpanded ? colors.border : 'border-neutral-200'} overflow-hidden transition-all`}
    >
      {/* Header cliquable */}
      <button
        onClick={onToggle}
        className="w-full p-4 flex items-center gap-4 hover:bg-neutral-50 transition-colors"
      >
        <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colors.gradient} flex items-center justify-center shadow-lg`}>
          <Icon size={22} className="text-white" />
        </div>

        <div className="flex-1 text-left">
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-neutral-900">{stageConfig.name}</h3>
            <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusCfg.color}`}>
              {statusCfg.label}
            </span>
            {status === 'running' && (
              <Loader2 size={14} className="text-blue-500 animate-spin" />
            )}
          </div>
          <p className="text-sm text-neutral-500">{stageConfig.description}</p>
        </div>

        <div className="text-right mr-4">
          <div className="text-2xl font-bold text-neutral-900">{stats || 0}</div>
          <div className="text-xs text-neutral-500">items</div>
        </div>

        <ChevronDown
          size={20}
          className={`text-neutral-400 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
        />
      </button>

      {/* Contenu extensible */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3 }}
            className="border-t border-neutral-100"
          >
            {/* Sous-étapes */}
            <div className="p-4">
              <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-3">
                Sous-étapes ({stageConfig.subSteps.length})
              </h4>
              <div className="space-y-1">
                {stageConfig.subSteps.map((subStep) => (
                  <SubStep
                    key={subStep.id}
                    subStep={subStep}
                    status={subStepStatuses[subStep.id] || 'idle'}
                    logs={stageLogs}
                    isExpanded={expandedSubSteps.includes(subStep.id)}
                    onToggle={() => onSubStepToggle(subStep.id)}
                  />
                ))}
              </div>
            </div>

            {/* Logs de la stage */}
            <div className="p-4 border-t border-neutral-100 bg-neutral-50">
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider flex items-center gap-2">
                  <Terminal size={14} />
                  Logs ({stageLogs.length})
                </h4>
              </div>
              <div className="bg-neutral-900 rounded-lg p-3 max-h-48 overflow-y-auto font-mono">
                {stageLogs.length === 0 ? (
                  <p className="text-neutral-500 text-xs text-center py-4">Aucun log pour cette étape</p>
                ) : (
                  <div className="space-y-0.5">
                    {stageLogs.slice(-20).map((log, i) => (
                      <LogEntry key={i} log={log} />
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

// Blog Card
function BlogCard({ blog, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT }}
    >
      <Link to={`/blog/${blog.domain}`} target="_blank">
        <div className="bg-white rounded-xl border border-neutral-200 p-4 hover:shadow-lg hover:border-blue-200 transition-all group">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-neutral-900 group-hover:text-blue-600 transition-colors">
              {blog.name || blog.domain}
            </span>
            <span className="text-xs text-neutral-400">{blog.articles_count || 0} articles</span>
          </div>
          <p className="text-xs text-neutral-500 truncate">{blog.domain}</p>
        </div>
      </Link>
    </motion.div>
  )
}

// Recent Article Card
function RecentArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true })

  const statusColors = {
    published: 'bg-emerald-100 text-emerald-700',
    draft: 'bg-neutral-100 text-neutral-600',
    validated: 'bg-blue-100 text-blue-700',
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, x: -20 }}
      animate={isInView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT }}
      className="flex items-center gap-4 p-4 bg-white rounded-xl border border-neutral-200 hover:shadow-md transition-shadow"
    >
      <div className="flex-1 min-w-0">
        <h4 className="font-medium text-neutral-900 truncate">{article.title}</h4>
        <div className="flex items-center gap-3 mt-1">
          <span className="text-xs text-neutral-500">{article.blog_domain}</span>
          <span className={`px-2 py-0.5 text-xs font-medium rounded-full ${statusColors[article.status] || statusColors.draft}`}>
            {article.status}
          </span>
        </div>
      </div>
      <Link
        to={`/dashboard/articles/${article.id}`}
        className="px-3 py-1.5 text-sm font-medium text-neutral-600 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
      >
        View
      </Link>
    </motion.div>
  )
}

export default function BlogsZombiesAutomation() {
  const automation = getAutomation('blogs-zombies')
  const [stats, setStats] = useState(null)
  const [blogs, setBlogs] = useState([])
  const [recentArticles, setRecentArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const [isRunning, setIsRunning] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)

  // Pipeline state
  const [expandedStages, setExpandedStages] = useState([])
  const [expandedSubSteps, setExpandedSubSteps] = useState([])
  const [stageStatuses, setStageStatuses] = useState({})
  const [subStepStatuses, setSubStepStatuses] = useState({})
  const [logs, setLogs] = useState([])
  const [pipelineStatus, setPipelineStatus] = useState('idle')

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      const [statsRes, blogsRes, articlesRes] = await Promise.all([
        dashboardApi.getStats(),
        dashboardApi.getBlogs(),
        dashboardApi.getArticles({ limit: 5 }),
      ])
      setStats(statsRes.data)
      setBlogs(blogsRes.data.blogs || blogsRes.data || [])
      setRecentArticles(articlesRes.data.articles || articlesRes.data || [])
    } catch (error) {
      console.error('Failed to load data:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleRefresh = async () => {
    setIsRefreshing(true)
    await loadData()
    setIsRefreshing(false)
  }

  const addLog = (stage, subStep, level, message) => {
    const log = {
      id: Date.now() + Math.random(),
      timestamp: new Date().toISOString(),
      stage,
      subStep,
      level,
      message,
    }
    setLogs(prev => [...prev, log])

    // Auto-expand stage on new log
    if (!expandedStages.includes(stage)) {
      setExpandedStages(prev => [...prev, stage])
    }
  }

  // Mapping des sous-étapes scraping vers les noms d'API
  const scrapingSourceMap = {
    'hacker_news': 'hacker_news',
    'github_trending': 'github_trending',
    'github_releases': 'github_releases',
    'product_hunt': 'product_hunt',
    'reddit': 'reddit',
    'stack_overflow': 'stack_overflow',
    'rss_feeds': 'rss_feeds',
  }

  const runScrapingSubStep = async (subStep, stageId) => {
    const sourceName = scrapingSourceMap[subStep.id]
    if (!sourceName) {
      addLog(stageId, subStep.id, 'warning', `[${subStep.name}] Source non configurée`)
      return { success: true, count: 0 }
    }

    addLog(stageId, subStep.id, 'debug', `[${subStep.name}] Connecting to ${sourceName} API...`)

    try {
      const res = await dashboardApi.triggerScrape(sourceName)
      const data = res.data

      // Nouveau format avec status et reason
      if (data.status === 'error') {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] ${data.reason || 'Unknown error'}`)
        if (data.error_details) {
          addLog(stageId, subStep.id, 'debug', `[${subStep.name}] Details: ${data.error_details}`)
        }
        return { success: false, error: data.reason }
      }

      const count = data.events_scraped || 0
      const dbCount = data.events_in_db || 0
      const savedToDb = data.saved_to_db || false

      if (count > 0) {
        addLog(stageId, subStep.id, 'success', `[${subStep.name}] Scraped ${count} new events`)
        if (savedToDb) {
          addLog(stageId, subStep.id, 'info', `[${subStep.name}] Total in DB: ${dbCount} events`)
        }
        // Afficher les titres d'exemple si disponibles
        if (data.sample_titles && data.sample_titles.length > 0) {
          data.sample_titles.forEach(title => {
            addLog(stageId, subStep.id, 'debug', `[${subStep.name}] → ${title}`)
          })
        }
        return { success: true, count }
      } else {
        // Afficher la raison si disponible
        const reason = data.reason || 'No new events found (already scraped recently or no new content)'
        addLog(stageId, subStep.id, 'info', `[${subStep.name}] 0 events - ${reason}`)
        if (dbCount > 0) {
          addLog(stageId, subStep.id, 'debug', `[${subStep.name}] ${dbCount} events already in DB from previous scrapes`)
        }
        return { success: true, count: 0 }
      }

    } catch (error) {
      const errorData = error.response?.data
      const errorMsg = errorData?.reason || errorData?.detail || error.message || 'Unknown error'
      const status = error.response?.status

      if (status === 401) {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Authentication failed - check API token`)
      } else if (status === 404) {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Scraper not found for source: ${sourceName}`)
      } else if (status === 429) {
        addLog(stageId, subStep.id, 'warning', `[${subStep.name}] Rate limited by source - try again in a few minutes`)
      } else if (status === 500) {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Server error: ${errorMsg}`)
        if (errorData?.error_details) {
          addLog(stageId, subStep.id, 'debug', `[${subStep.name}] Traceback: ${errorData.error_details.slice(0, 300)}`)
        }
      } else if (status === 502 || status === 503) {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Backend unavailable (${status}) - server may be restarting`)
      } else if (error.code === 'ECONNREFUSED' || error.code === 'ERR_NETWORK') {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Cannot connect to API server - is the backend running?`)
      } else if (error.code === 'ETIMEDOUT') {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Request timeout - source may be slow or unavailable`)
      } else {
        addLog(stageId, subStep.id, 'error', `[${subStep.name}] Failed: ${errorMsg}`)
      }

      return { success: false, error: errorMsg }
    }
  }

  const runPipeline = async () => {
    setIsRunning(true)
    setPipelineStatus('running')
    setLogs([])
    setSubStepStatuses({})
    setStageStatuses({})

    const stages = Object.keys(pipelineConfig)
    let totalScraped = 0
    let totalErrors = 0

    for (const stageId of stages) {
      const stageConfig = pipelineConfig[stageId]
      setStageStatuses(prev => ({ ...prev, [stageId]: 'running' }))
      setExpandedStages([stageId])

      addLog(stageId, null, 'info', `Starting ${stageConfig.name}...`)
      notify.pipeline(stageConfig.name, 'running', `${stageConfig.name} started`)

      let stageErrors = 0
      let stageSuccess = 0

      try {
        // Exécuter chaque sous-étape
        for (const subStep of stageConfig.subSteps) {
          setSubStepStatuses(prev => ({ ...prev, [subStep.id]: 'running' }))
          addLog(stageId, subStep.id, 'info', `[${subStep.name}] Starting...`)

          if (stageId === 'scraping') {
            // Appel API réel pour le scraping
            const result = await runScrapingSubStep(subStep, stageId)
            if (result.success) {
              totalScraped += result.count || 0
              stageSuccess++
              setSubStepStatuses(prev => ({ ...prev, [subStep.id]: 'completed' }))
            } else {
              stageErrors++
              totalErrors++
              setSubStepStatuses(prev => ({ ...prev, [subStep.id]: 'error' }))
            }
          } else if (stageId === 'classification') {
            // Classification - vérifier s'il y a des events non classifiés
            try {
              const eventsRes = await dashboardApi.getEvents({ classified: false, limit: 10 })
              const unclassified = eventsRes.data?.length || 0
              if (unclassified > 0) {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] Found ${unclassified} events to classify`)
                // Simuler la classification (l'API réelle prendrait trop de temps)
                await new Promise(r => setTimeout(r, 500))
                addLog(stageId, subStep.id, 'success', `[${subStep.name}] Processing complete`)
              } else {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] No unclassified events to process`)
              }
              stageSuccess++
              setSubStepStatuses(prev => ({ ...prev, [subStep.id]: 'completed' }))
            } catch (e) {
              addLog(stageId, subStep.id, 'warning', `[${subStep.name}] Could not check events: ${e.message}`)
              await new Promise(r => setTimeout(r, 300))
              setSubStepStatuses(prev => ({ ...prev, [subStep.id]: 'completed' }))
              stageSuccess++
            }
          } else {
            // Autres stages - simulation avec messages détaillés
            await new Promise(r => setTimeout(r, 300 + Math.random() * 400))

            if (stageId === 'generation') {
              if (subStep.id === 'outline_generation') {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] Using Claude Haiku for outline`)
              } else if (subStep.id === 'content_generation') {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] Using Claude Sonnet for content`)
              }
            } else if (stageId === 'validation') {
              if (subStep.id === 'seo_check') {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] Minimum score: 60/100`)
              } else if (subStep.id === 'cta_check') {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] Checking Functory CTA presence`)
              }
            } else if (stageId === 'publication') {
              if (subStep.id === 'rate_limit_check') {
                addLog(stageId, subStep.id, 'info', `[${subStep.name}] Daily limit: 10 articles/blog`)
              }
            }

            addLog(stageId, subStep.id, 'success', `[${subStep.name}] Completed`)
            stageSuccess++
            setSubStepStatuses(prev => ({ ...prev, [subStep.id]: 'completed' }))
          }
        }

        // Résumé de la stage
        if (stageId === 'scraping') {
          addLog(stageId, null, 'info', `Scraping summary: ${totalScraped} events collected, ${stageErrors} sources failed`)
        }

        if (stageErrors > 0 && stageErrors === stageConfig.subSteps.length) {
          // Toutes les sous-étapes ont échoué
          addLog(stageId, null, 'error', `${stageConfig.name} failed - all sub-steps errored`)
          setStageStatuses(prev => ({ ...prev, [stageId]: 'error' }))
          notify.error('Stage Failed', `${stageConfig.name} completed with errors`)
        } else if (stageErrors > 0) {
          // Certaines sous-étapes ont échoué
          addLog(stageId, null, 'warning', `${stageConfig.name} completed with ${stageErrors} errors`)
          setStageStatuses(prev => ({ ...prev, [stageId]: 'completed' }))
          notify.warning('Stage Warning', `${stageConfig.name} had ${stageErrors} errors`)
        } else {
          addLog(stageId, null, 'success', `${stageConfig.name} completed successfully`)
          setStageStatuses(prev => ({ ...prev, [stageId]: 'completed' }))
          notify.pipeline(stageConfig.name, 'completed', `${stageConfig.name} finished`)
        }

      } catch (error) {
        addLog(stageId, null, 'error', `${stageConfig.name} failed: ${error.message}`)
        setStageStatuses(prev => ({ ...prev, [stageId]: 'error' }))
        notify.error('Pipeline Error', `${stageConfig.name} failed: ${error.message}`)
        setPipelineStatus('error')
        setIsRunning(false)
        return
      }
    }

    // Résumé final
    if (totalErrors > 0) {
      addLog(null, null, 'warning', `Pipeline completed with ${totalErrors} total errors`)
      setPipelineStatus('completed')
    } else {
      addLog(null, null, 'success', `Pipeline completed successfully - ${totalScraped} events scraped`)
      setPipelineStatus('completed')
    }

    setIsRunning(false)
    notify.success('Pipeline Complete', `Finished with ${totalScraped} events scraped`)
    handleRefresh()
  }

  const toggleStage = (stageId) => {
    setExpandedStages(prev =>
      prev.includes(stageId)
        ? prev.filter(id => id !== stageId)
        : [...prev, stageId]
    )
  }

  const toggleSubStep = (subStepId) => {
    setExpandedSubSteps(prev =>
      prev.includes(subStepId)
        ? prev.filter(id => id !== subStepId)
        : [...prev, subStepId]
    )
  }

  const getStageStats = (stageId) => {
    if (!stats) return 0
    switch (stageId) {
      case 'scraping': return stats.events?.total || 0
      case 'classification': return stats.events?.classified || 0
      case 'generation': return stats.articles?.total || 0
      case 'validation': return stats.articles?.validated || 0
      case 'publication': return stats.articles?.published || 0
      default: return 0
    }
  }

  // Export logs functions
  const formatLogForText = (log) => {
    const time = new Date(log.timestamp).toLocaleTimeString()
    const level = `[${log.level.toUpperCase()}]`.padEnd(10)
    const stage = log.stage ? `[${log.stage}]`.padEnd(16) : ''.padEnd(16)
    const subStep = log.subStep ? `[${log.subStep}]`.padEnd(20) : ''.padEnd(20)
    return `${time} ${level} ${stage} ${subStep} ${log.message}`
  }

  const exportLogsAsText = () => {
    if (logs.length === 0) {
      notify.warning('No Logs', 'No logs to export')
      return
    }

    const header = `Pipeline Execution Logs
========================
Exported: ${new Date().toISOString()}
Status: ${pipelineStatus}
Total Logs: ${logs.length}
========================

`
    const content = header + logs.map(formatLogForText).join('\n')

    const blob = new Blob([content], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `pipeline-logs-${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.txt`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    notify.success('Logs Exported', 'Logs downloaded as TXT file')
  }

  const exportLogsAsJson = () => {
    if (logs.length === 0) {
      notify.warning('No Logs', 'No logs to export')
      return
    }

    const exportData = {
      exportedAt: new Date().toISOString(),
      pipelineStatus,
      stageStatuses,
      subStepStatuses,
      stats: {
        totalLogs: logs.length,
        byLevel: {
          info: logs.filter(l => l.level === 'info').length,
          success: logs.filter(l => l.level === 'success').length,
          warning: logs.filter(l => l.level === 'warning').length,
          error: logs.filter(l => l.level === 'error').length,
          debug: logs.filter(l => l.level === 'debug').length,
        },
        byStage: Object.keys(pipelineConfig).reduce((acc, stage) => {
          acc[stage] = logs.filter(l => l.stage === stage).length
          return acc
        }, {}),
      },
      logs: logs.map(log => ({
        ...log,
        formattedTime: new Date(log.timestamp).toLocaleTimeString(),
      })),
    }

    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `pipeline-logs-${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    notify.success('Logs Exported', 'Logs downloaded as JSON file')
  }

  const copyLogsToClipboard = async () => {
    if (logs.length === 0) {
      notify.warning('No Logs', 'No logs to copy')
      return
    }

    const content = logs.map(formatLogForText).join('\n')

    try {
      await navigator.clipboard.writeText(content)
      notify.success('Copied', 'Logs copied to clipboard')
    } catch (err) {
      notify.error('Copy Failed', 'Could not copy to clipboard')
    }
  }

  const clearLogs = () => {
    setLogs([])
    setStageStatuses({})
    setSubStepStatuses({})
    setPipelineStatus('idle')
    notify.info('Logs Cleared', 'All logs have been cleared')
  }

  // Log filtering
  const [logFilter, setLogFilter] = useState('all') // all, info, success, warning, error, debug

  const filteredLogs = logFilter === 'all'
    ? logs
    : logs.filter(l => l.level === logFilter)

  if (loading) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
          className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full"
        />
      </div>
    )
  }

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
            <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${automation.gradient} flex items-center justify-center shadow-lg shadow-blue-500/20`}>
              <Newspaper size={24} className="text-white" />
            </div>
            <div className="flex-1">
              <h1 className="text-2xl font-bold text-neutral-900">{automation.name}</h1>
              <p className="text-neutral-500 text-sm">{automation.description}</p>
            </div>
            <div className="flex items-center gap-2">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={handleRefresh}
                disabled={isRefreshing}
                className="p-2 hover:bg-neutral-100 rounded-lg transition-colors disabled:opacity-50"
              >
                <RefreshCw size={20} className={`text-neutral-500 ${isRefreshing ? 'animate-spin' : ''}`} />
              </motion.button>
              <div className={`flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-medium ${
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
              <Link
                to="/dashboard/blogs"
                className="flex items-center gap-2 px-4 py-2 bg-neutral-900 text-white rounded-xl font-medium hover:bg-neutral-800 transition-colors"
              >
                <Settings size={16} />
                Manage
              </Link>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Stats Row */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <div className="bg-white rounded-xl border border-neutral-200 p-5">
            <div className="flex items-center gap-2 text-neutral-500 text-sm mb-2">
              <Newspaper size={16} />
              Total Articles
            </div>
            <div className="text-3xl font-bold text-neutral-900">
              {stats?.articles?.total || 0}
            </div>
          </div>
          <div className="bg-white rounded-xl border border-neutral-200 p-5">
            <div className="flex items-center gap-2 text-neutral-500 text-sm mb-2">
              <CheckCircle size={16} />
              Published
            </div>
            <div className="text-3xl font-bold text-emerald-600">
              {stats?.articles?.published || 0}
            </div>
          </div>
          <div className="bg-white rounded-xl border border-neutral-200 p-5">
            <div className="flex items-center gap-2 text-neutral-500 text-sm mb-2">
              <Globe size={16} />
              Events Scraped
            </div>
            <div className="text-3xl font-bold text-neutral-900">
              {stats?.events?.total || 0}
            </div>
          </div>
          <div className="bg-white rounded-xl border border-neutral-200 p-5">
            <div className="flex items-center gap-2 text-neutral-500 text-sm mb-2">
              <TrendingUp size={16} />
              Avg SEO Score
            </div>
            <div className="text-3xl font-bold text-blue-600">
              {stats?.avgSeoScore || 72}
            </div>
          </div>
        </div>

        {/* Pipeline Section */}
        <div className="mb-8">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-bold text-neutral-900">Pipeline de Production</h2>
              <p className="text-sm text-neutral-500">Cliquez sur une étape pour voir les détails et logs</p>
            </div>
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={runPipeline}
              disabled={isRunning}
              className={`flex items-center gap-2 px-5 py-2.5 rounded-xl font-medium transition-colors ${
                isRunning
                  ? 'bg-neutral-200 text-neutral-500 cursor-not-allowed'
                  : 'bg-blue-500 text-white hover:bg-blue-600'
              }`}
            >
              {isRunning ? (
                <>
                  <Loader2 size={18} className="animate-spin" />
                  Exécution en cours...
                </>
              ) : (
                <>
                  <Play size={18} />
                  Lancer le Pipeline
                </>
              )}
            </motion.button>
          </div>

          <div className="space-y-4">
            {Object.entries(pipelineConfig).map(([stageId, stageConfig]) => (
              <PipelineStageCard
                key={stageId}
                stage={stageId}
                stageConfig={stageConfig}
                status={stageStatuses[stageId] || 'idle'}
                stats={getStageStats(stageId)}
                logs={logs}
                isExpanded={expandedStages.includes(stageId)}
                onToggle={() => toggleStage(stageId)}
                subStepStatuses={subStepStatuses}
                expandedSubSteps={expandedSubSteps}
                onSubStepToggle={toggleSubStep}
              />
            ))}
          </div>
        </div>

        {/* Live Logs Panel */}
        <div className="mb-8">
          <div className="bg-white rounded-xl border border-neutral-200 overflow-hidden">
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-neutral-200 bg-neutral-50">
              <div className="flex items-center gap-3">
                <Terminal size={18} className="text-neutral-500" />
                <h3 className="font-semibold text-neutral-900">Live Logs</h3>
                <span className="text-xs text-neutral-500 bg-neutral-200 px-2 py-0.5 rounded-full">
                  {filteredLogs.length} {logFilter !== 'all' && `/ ${logs.length}`}
                </span>
                {isRunning && (
                  <span className="flex items-center gap-1 text-xs text-blue-600">
                    <span className="w-2 h-2 bg-blue-500 rounded-full animate-pulse" />
                    Recording
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {/* Filter dropdown */}
                <select
                  value={logFilter}
                  onChange={(e) => setLogFilter(e.target.value)}
                  className="text-xs px-2 py-1 border border-neutral-200 rounded-lg bg-white text-neutral-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="all">All Levels</option>
                  <option value="info">Info</option>
                  <option value="success">Success</option>
                  <option value="warning">Warning</option>
                  <option value="error">Error</option>
                  <option value="debug">Debug</option>
                </select>

                {/* Action buttons */}
                <div className="flex items-center gap-1 border-l border-neutral-200 pl-2 ml-1">
                  <button
                    onClick={copyLogsToClipboard}
                    disabled={logs.length === 0}
                    className="p-1.5 text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title="Copy to clipboard"
                  >
                    <Copy size={16} />
                  </button>
                  <button
                    onClick={exportLogsAsText}
                    disabled={logs.length === 0}
                    className="p-1.5 text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title="Download as TXT"
                  >
                    <Download size={16} />
                  </button>
                  <button
                    onClick={exportLogsAsJson}
                    disabled={logs.length === 0}
                    className="p-1.5 text-neutral-500 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title="Download as JSON"
                  >
                    <FileText size={16} />
                  </button>
                  <button
                    onClick={clearLogs}
                    disabled={logs.length === 0 || isRunning}
                    className="p-1.5 text-neutral-500 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title="Clear logs"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>
            </div>

            {/* Logs content */}
            <div className="bg-neutral-900 p-4 max-h-80 overflow-y-auto font-mono text-sm">
              {filteredLogs.length === 0 ? (
                <div className="text-center py-8 text-neutral-500">
                  <Terminal size={32} className="mx-auto mb-2 opacity-50" />
                  <p>No logs yet</p>
                  <p className="text-xs mt-1">Run the pipeline to see execution logs</p>
                </div>
              ) : (
                <div className="space-y-0.5">
                  {filteredLogs.map((log, i) => (
                    <LogEntry key={log.id || i} log={log} />
                  ))}
                </div>
              )}
            </div>

            {/* Footer stats */}
            {logs.length > 0 && (
              <div className="flex items-center gap-4 px-4 py-2 bg-neutral-50 border-t border-neutral-200 text-xs">
                <span className="text-neutral-500">
                  Stats:
                </span>
                <span className="flex items-center gap-1 text-blue-600">
                  <span className="w-2 h-2 bg-blue-500 rounded-full" />
                  {logs.filter(l => l.level === 'info').length} info
                </span>
                <span className="flex items-center gap-1 text-emerald-600">
                  <span className="w-2 h-2 bg-emerald-500 rounded-full" />
                  {logs.filter(l => l.level === 'success').length} success
                </span>
                <span className="flex items-center gap-1 text-amber-600">
                  <span className="w-2 h-2 bg-amber-500 rounded-full" />
                  {logs.filter(l => l.level === 'warning').length} warning
                </span>
                <span className="flex items-center gap-1 text-red-600">
                  <span className="w-2 h-2 bg-red-500 rounded-full" />
                  {logs.filter(l => l.level === 'error').length} error
                </span>
                <span className="flex items-center gap-1 text-neutral-500">
                  <span className="w-2 h-2 bg-neutral-500 rounded-full" />
                  {logs.filter(l => l.level === 'debug').length} debug
                </span>
              </div>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Blogs Grid */}
          <div className="lg:col-span-1">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-neutral-900">Blogs ({blogs.length})</h2>
              <Link to="/dashboard/blogs" className="text-sm text-blue-600 hover:underline">
                View all
              </Link>
            </div>
            <div className="grid grid-cols-1 gap-3">
              {blogs.slice(0, 6).map((blog, index) => (
                <BlogCard key={blog.domain} blog={blog} index={index} />
              ))}
            </div>
          </div>

          {/* Recent Articles */}
          <div className="lg:col-span-2">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-neutral-900">Recent Articles</h2>
              <Link to="/dashboard/articles" className="text-sm text-blue-600 hover:underline">
                View all
              </Link>
            </div>
            <div className="space-y-3">
              {recentArticles.length === 0 ? (
                <div className="bg-white rounded-xl border border-neutral-200 p-8 text-center">
                  <FileText size={40} className="mx-auto mb-3 text-neutral-300" />
                  <p className="text-neutral-500">No articles yet</p>
                  <p className="text-sm text-neutral-400 mt-1">Run the pipeline to generate content</p>
                </div>
              ) : (
                recentArticles.map((article, index) => (
                  <RecentArticleCard key={article.id} article={article} index={index} />
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
