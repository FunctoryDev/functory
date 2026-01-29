// Data Analyst Scout Page - Find undervalued data analyst repos
import { useState, useEffect, useRef } from 'react'
import { motion, useInView, useMotionValue, animate } from 'framer-motion'
import {
  Star, GitFork, RefreshCw, Search, Filter, ExternalLink,
  Database, Clock, X, BarChart2, PieChart, Table2,
  FileSpreadsheet, Workflow, BookOpen, Code, TrendingDown,
  DollarSign, CheckCircle, XCircle
} from 'lucide-react'
import { dataAnalystScoutApi } from '../../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

// Category icon mapping
const CATEGORY_ICONS = {
  visualization: BarChart2,
  analysis: PieChart,
  dashboard: Table2,
  etl: Workflow,
  automation: FileSpreadsheet,
  notebooks: BookOpen
}

// Category color mapping
const CATEGORY_COLORS = {
  visualization: 'blue',
  analysis: 'green',
  dashboard: 'purple',
  etl: 'orange',
  automation: 'amber',
  notebooks: 'indigo'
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
    red: 'from-red-500 to-red-600',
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

// Score badge component
function ScoreBadge({ score, label }) {
  const getColor = (s) => {
    if (s >= 70) return 'bg-emerald-100 text-emerald-700 border-emerald-200'
    if (s >= 50) return 'bg-blue-100 text-blue-700 border-blue-200'
    if (s >= 30) return 'bg-amber-100 text-amber-700 border-amber-200'
    return 'bg-neutral-100 text-neutral-600 border-neutral-200'
  }

  return (
    <div className={`px-2.5 py-1 rounded-lg text-sm font-semibold border ${getColor(score)}`}>
      {label && <span className="text-xs font-normal mr-1">{label}</span>}
      {score.toFixed(1)}
    </div>
  )
}

// Monetization badge
function MonetizationBadge({ isMonetized }) {
  if (isMonetized) {
    return (
      <div className="flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-medium bg-red-100 text-red-600">
        <DollarSign size={12} />
        <span>Monetized</span>
      </div>
    )
  }
  return (
    <div className="flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-medium bg-emerald-100 text-emerald-600">
      <CheckCircle size={12} />
      <span>Not Monetized</span>
    </div>
  )
}

// Undervalued badge
function UndervaluedBadge({ score }) {
  if (score < 5) return null

  const color = score >= 7
    ? 'bg-gradient-to-r from-violet-500 to-purple-600'
    : 'bg-gradient-to-r from-blue-500 to-indigo-600'

  return (
    <div className={`flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-semibold text-white ${color}`}>
      <TrendingDown size={12} />
      <span>Undervalued</span>
    </div>
  )
}

// Category badge component
function CategoryBadge({ category }) {
  const colorMap = {
    blue: 'bg-blue-100 text-blue-700 border-blue-200',
    green: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    purple: 'bg-purple-100 text-purple-700 border-purple-200',
    orange: 'bg-orange-100 text-orange-700 border-orange-200',
    amber: 'bg-amber-100 text-amber-700 border-amber-200',
    indigo: 'bg-indigo-100 text-indigo-700 border-indigo-200',
  }
  const Icon = CATEGORY_ICONS[category] || BarChart2
  const color = CATEGORY_COLORS[category] || 'blue'

  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-medium border ${colorMap[color]}`}>
      <Icon size={12} />
      {category}
    </span>
  )
}

// Repository card component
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

            {/* Stats row */}
            <div className="flex items-center gap-4 text-sm text-neutral-500">
              <span className="flex items-center gap-1">
                <Star size={14} className="text-amber-500" />
                {repo.stars?.toLocaleString() || 0}
              </span>
              <span className="flex items-center gap-1">
                <GitFork size={14} />
                {repo.forks?.toLocaleString() || 0}
              </span>
              {repo.language && (
                <span className="flex items-center gap-1">
                  <Code size={14} />
                  {repo.language}
                </span>
              )}
              {repo.notebook_count > 0 && (
                <span className="flex items-center gap-1">
                  <BookOpen size={14} className="text-indigo-500" />
                  {repo.notebook_count} notebooks
                </span>
              )}
            </div>

            {/* Category & Tools */}
            <div className="flex flex-wrap gap-1.5 mt-3">
              {repo.category && <CategoryBadge category={repo.category} />}
              {repo.data_tools && repo.data_tools.slice(0, 4).map((tool) => (
                <span
                  key={tool}
                  className="px-2 py-0.5 rounded-md bg-neutral-100 text-neutral-600 text-xs"
                >
                  {tool}
                </span>
              ))}
            </div>
          </div>

          {/* Scores */}
          <div className="shrink-0 flex flex-col items-end gap-2">
            <ScoreBadge score={repo.total_score} />
            <MonetizationBadge isMonetized={repo.is_monetized} />
            <UndervaluedBadge score={repo.undervalued_score} />
          </div>
        </div>
      </motion.a>
    </motion.div>
  )
}

// Category card component
function CategoryCard({ category, isSelected, onClick, index }) {
  const Icon = CATEGORY_ICONS[category.id] || BarChart2
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  const bgColors = {
    blue: 'from-blue-500 to-blue-600',
    green: 'from-emerald-500 to-emerald-600',
    purple: 'from-purple-500 to-purple-600',
    orange: 'from-orange-500 to-orange-600',
    amber: 'from-amber-500 to-amber-600',
    indigo: 'from-indigo-500 to-indigo-600',
  }

  return (
    <motion.button
      ref={ref}
      initial={{ opacity: 0, y: 20, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT_EXPO }}
      whileHover={{ y: -4, scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className={`relative p-4 rounded-2xl border-2 transition-all duration-300 text-left overflow-hidden ${
        isSelected
          ? 'border-black bg-black text-white'
          : 'border-neutral-200 bg-white hover:border-neutral-300'
      }`}
    >
      <div className={`absolute -right-4 -bottom-4 opacity-10 transition-opacity ${isSelected ? 'opacity-20' : ''}`}>
        <Icon size={80} strokeWidth={1} />
      </div>

      <div className="relative z-10">
        <div className="flex items-start justify-between mb-2">
          <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${
            isSelected
              ? 'bg-white/20'
              : `bg-gradient-to-br ${bgColors[category.color]}`
          }`}>
            <Icon size={20} className={isSelected ? 'text-white' : 'text-white'} />
          </div>
          {category.count > 0 && (
            <span className={`text-xs font-semibold px-2 py-1 rounded-full ${
              isSelected
                ? 'bg-white/20 text-white'
                : 'bg-neutral-100 text-neutral-600'
            }`}>
              {category.count}
            </span>
          )}
        </div>

        <h3 className={`font-semibold text-sm mb-1 ${isSelected ? 'text-white' : 'text-black'}`}>
          {category.name}
        </h3>
        <p className={`text-xs line-clamp-2 ${isSelected ? 'text-white/70' : 'text-neutral-500'}`}>
          {category.description}
        </p>
      </div>
    </motion.button>
  )
}

// Data tools cloud component
function ToolsCloud({ tools, onToolClick, selectedTool }) {
  const maxCount = Math.max(...tools.map(t => t.count), 1)

  return (
    <div className="flex flex-wrap gap-2">
      {tools.slice(0, 12).map((tool) => {
        const size = Math.max(0.75, (tool.count / maxCount) * 0.5 + 0.75)
        const isSelected = selectedTool === tool.tool

        return (
          <motion.button
            key={tool.tool}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => onToolClick(isSelected ? null : tool.tool)}
            className={`px-3 py-1.5 rounded-xl text-sm font-medium transition-all ${
              isSelected
                ? 'bg-black text-white'
                : 'bg-neutral-100 text-neutral-600 hover:bg-neutral-200'
            }`}
            style={{ fontSize: `${size}rem` }}
          >
            {tool.tool}
            <span className="ml-1.5 opacity-60">({tool.count})</span>
          </motion.button>
        )
      })}
    </div>
  )
}

export default function DataAnalystScoutPage() {
  const [stats, setStats] = useState(null)
  const [repos, setRepos] = useState([])
  const [categories, setCategories] = useState([])
  const [dataTools, setDataTools] = useState([])
  const [languages, setLanguages] = useState([])
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)

  // Filters
  const [search, setSearch] = useState('')
  const [selectedLanguage, setSelectedLanguage] = useState('')
  const [selectedCategory, setSelectedCategory] = useState(null)
  const [selectedTool, setSelectedTool] = useState(null)
  const [minScore, setMinScore] = useState(null)
  const [showOnlyNotMonetized, setShowOnlyNotMonetized] = useState(true)
  const [orderBy, setOrderBy] = useState('total_score')
  const [showFilters, setShowFilters] = useState(false)

  useEffect(() => {
    loadInitialData()
  }, [])

  useEffect(() => {
    loadRepos()
  }, [selectedLanguage, selectedCategory, selectedTool, minScore, showOnlyNotMonetized, orderBy])

  const loadInitialData = async () => {
    try {
      const [statsRes, reposRes, catsRes, toolsRes, langsRes] = await Promise.all([
        dataAnalystScoutApi.getStats(),
        dataAnalystScoutApi.getRepos({ limit: 50, is_monetized: false }),
        dataAnalystScoutApi.getCategories(),
        dataAnalystScoutApi.getDataTools(),
        dataAnalystScoutApi.getLanguages(),
      ])
      setStats(statsRes.data)
      setRepos(reposRes.data)
      setCategories(catsRes.data)
      setDataTools(toolsRes.data)
      setLanguages(langsRes.data)
    } catch (error) {
      console.error('Failed to load Data Analyst Scout data:', error)
    } finally {
      setLoading(false)
    }
  }

  const loadRepos = async () => {
    try {
      const params = {
        limit: 50,
        order_by: orderBy,
      }
      if (selectedLanguage) params.language = selectedLanguage
      if (selectedCategory) params.category = selectedCategory
      if (minScore) params.min_score = minScore
      if (showOnlyNotMonetized) params.is_monetized = false
      if (search) params.search = search

      const res = await dataAnalystScoutApi.getRepos(params)
      let filteredRepos = res.data

      // Client-side tool filtering
      if (selectedTool) {
        filteredRepos = filteredRepos.filter(r =>
          r.data_tools && r.data_tools.includes(selectedTool)
        )
      }

      setRepos(filteredRepos)
    } catch (error) {
      console.error('Failed to load repos:', error)
    }
  }

  const handleSearch = (e) => {
    e.preventDefault()
    loadRepos()
  }

  const handleScan = async (query = null) => {
    setScanning(true)
    try {
      const res = await dataAnalystScoutApi.triggerScan({ query, quick: false })
      if (res.data.success) {
        alert(`Scan completed successfully!`)
        loadInitialData()
      } else {
        alert(`Scan failed: ${res.data.error}`)
      }
    } catch (error) {
      alert('Scan failed: ' + error.message)
    } finally {
      setScanning(false)
    }
  }

  const clearFilters = () => {
    setSearch('')
    setSelectedLanguage('')
    setSelectedCategory(null)
    setSelectedTool(null)
    setMinScore(null)
    setShowOnlyNotMonetized(true)
    setOrderBy('total_score')
  }

  const hasActiveFilters = search || selectedLanguage || selectedCategory || selectedTool || minScore || !showOnlyNotMonetized

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
        >
          <RefreshCw size={32} className="text-neutral-300" />
        </motion.div>
      </div>
    )
  }

  return (
    <div className="p-6 lg:p-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        >
          <div className="flex items-center gap-3 mb-2">
            <motion.div
              animate={{ scale: [1, 1.1, 1] }}
              transition={{ duration: 2, repeat: Infinity }}
              className="w-2 h-2 rounded-full bg-emerald-500"
            />
            <span className="text-sm font-medium text-neutral-500 uppercase tracking-wider">Data Analyst Scout</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-black tracking-tight">
            Undervalued Repos
          </h1>
          <p className="text-neutral-500 mt-2 text-lg">
            Discover undervalued data analyst GitHub repos that are not monetized.
          </p>
        </motion.div>

        <div className="flex gap-3">
          <motion.button
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            whileHover={{ scale: 1.02, y: -2 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => handleScan()}
            disabled={scanning}
            className="btn btn-primary h-12 px-6"
          >
            {scanning ? (
              <motion.div animate={{ rotate: 360 }} transition={{ duration: 1, repeat: Infinity, ease: "linear" }}>
                <RefreshCw size={18} />
              </motion.div>
            ) : (
              <Search size={18} />
            )}
            {scanning ? 'Scanning...' : 'Scan All'}
          </motion.button>
        </div>
      </div>

      {/* Stats Grid */}
      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6">
          <StatCard
            title="Total Repos"
            value={stats.total_repos}
            subtitle="In database"
            icon={Database}
            color="blue"
            index={0}
          />
          <StatCard
            title="Not Monetized"
            value={stats.not_monetized_repos}
            subtitle="No sponsors/donations"
            icon={CheckCircle}
            color="green"
            index={1}
          />
          <StatCard
            title="Undervalued"
            value={stats.undervalued_repos}
            subtitle="High potential, low stars"
            icon={TrendingDown}
            color="purple"
            index={2}
          />
          <StatCard
            title="High Score"
            value={stats.high_score_repos}
            subtitle="Score >= 50"
            icon={Star}
            color="amber"
            index={3}
          />
        </div>
      )}

      {/* Categories Grid */}
      {categories.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.15 }}
        >
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
                <PieChart size={20} className="text-white" />
              </div>
              <div>
                <h2 className="font-semibold text-lg text-black">Categories</h2>
                <p className="text-xs text-neutral-400">Filter by analysis type</p>
              </div>
            </div>
            {selectedCategory && (
              <motion.button
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                whileHover={{ scale: 1.05 }}
                onClick={() => setSelectedCategory(null)}
                className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-neutral-100 text-neutral-600 text-sm hover:bg-neutral-200 transition-colors"
              >
                <X size={14} />
                Clear filter
              </motion.button>
            )}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            {categories.map((cat, index) => (
              <CategoryCard
                key={cat.id}
                category={cat}
                isSelected={selectedCategory === cat.id}
                onClick={() => setSelectedCategory(selectedCategory === cat.id ? null : cat.id)}
                index={index}
              />
            ))}
          </div>
        </motion.div>
      )}

      {/* Filters & Search */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="card p-4"
      >
        <div className="flex flex-col md:flex-row gap-4">
          {/* Search */}
          <form onSubmit={handleSearch} className="flex-1">
            <div className="relative">
              <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search repos..."
                className="w-full h-12 pl-12 pr-4 rounded-xl border border-neutral-200 focus:border-black focus:ring-1 focus:ring-black transition-all"
              />
            </div>
          </form>

          {/* Order By */}
          <select
            value={orderBy}
            onChange={(e) => setOrderBy(e.target.value)}
            className="h-12 px-4 rounded-xl border border-neutral-200 focus:border-black focus:ring-1 focus:ring-black bg-white"
          >
            <option value="total_score">Sort by Score</option>
            <option value="undervalued_score">Sort by Undervalued</option>
            <option value="quality_score">Sort by Quality</option>
            <option value="stars">Sort by Stars</option>
            <option value="last_updated">Sort by Updated</option>
          </select>

          {/* Not Monetized Toggle */}
          <button
            onClick={() => setShowOnlyNotMonetized(!showOnlyNotMonetized)}
            className={`h-12 px-4 rounded-xl border flex items-center gap-2 transition-all ${
              showOnlyNotMonetized
                ? 'bg-emerald-500 text-white border-emerald-500'
                : 'border-neutral-200 hover:border-neutral-300'
            }`}
          >
            {showOnlyNotMonetized ? <CheckCircle size={18} /> : <XCircle size={18} />}
            Not Monetized
          </button>

          {/* Filter Toggle */}
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setShowFilters(!showFilters)}
            className={`h-12 px-4 rounded-xl border flex items-center gap-2 transition-all ${
              showFilters || hasActiveFilters
                ? 'bg-black text-white border-black'
                : 'border-neutral-200 hover:border-neutral-300'
            }`}
          >
            <Filter size={18} />
            Filters
            {hasActiveFilters && (
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
            )}
          </motion.button>
        </div>

        {/* Expanded Filters */}
        {showFilters && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="mt-4 pt-4 border-t border-neutral-100"
          >
            <div className="flex flex-wrap gap-4">
              {/* Language Filter */}
              <div>
                <label className="text-sm font-medium text-neutral-500 mb-2 block">Language</label>
                <select
                  value={selectedLanguage}
                  onChange={(e) => setSelectedLanguage(e.target.value)}
                  className="h-10 px-3 rounded-lg border border-neutral-200 focus:border-black bg-white text-sm"
                >
                  <option value="">All Languages</option>
                  {languages.slice(0, 15).map((lang) => (
                    <option key={lang.language} value={lang.language}>
                      {lang.language} ({lang.count})
                    </option>
                  ))}
                </select>
              </div>

              {/* Min Score Filter */}
              <div>
                <label className="text-sm font-medium text-neutral-500 mb-2 block">Min Score</label>
                <select
                  value={minScore || ''}
                  onChange={(e) => setMinScore(e.target.value ? Number(e.target.value) : null)}
                  className="h-10 px-3 rounded-lg border border-neutral-200 focus:border-black bg-white text-sm"
                >
                  <option value="">Any Score</option>
                  <option value="70">70+ (Excellent)</option>
                  <option value="50">50+ (Good)</option>
                  <option value="30">30+ (Moderate)</option>
                </select>
              </div>

              {/* Clear Filters */}
              {hasActiveFilters && (
                <motion.button
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  whileHover={{ scale: 1.02 }}
                  onClick={clearFilters}
                  className="h-10 px-4 rounded-lg bg-red-50 text-red-600 hover:bg-red-100 transition-colors flex items-center gap-2 self-end"
                >
                  <X size={16} />
                  Clear All
                </motion.button>
              )}
            </div>
          </motion.div>
        )}
      </motion.div>

      {/* Data Tools */}
      {dataTools.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="card p-6"
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center">
              <Code size={20} className="text-neutral-600" />
            </div>
            <div>
              <h2 className="font-semibold text-lg text-black">Data Tools</h2>
              <p className="text-xs text-neutral-400">Click to filter by tool</p>
            </div>
          </div>
          <ToolsCloud
            tools={dataTools}
            onToolClick={setSelectedTool}
            selectedTool={selectedTool}
          />
        </motion.div>
      )}

      {/* Repos List */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.4 }}
        className="card overflow-hidden"
      >
        <div className="p-6 border-b border-neutral-100 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center">
              <Database size={20} className="text-neutral-600" />
            </div>
            <div>
              <h2 className="font-semibold text-lg text-black">Repositories</h2>
              <p className="text-xs text-neutral-400">{repos.length} repos found</p>
            </div>
          </div>
          {stats?.last_scan && (
            <div className="flex items-center gap-2 text-sm text-neutral-400">
              <Clock size={14} />
              Last scan: {new Date(stats.last_scan).toLocaleDateString()}
            </div>
          )}
        </div>

        <div className="divide-y divide-neutral-100">
          {repos.length === 0 ? (
            <div className="p-12 text-center">
              <motion.div
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                transition={{ type: "spring", stiffness: 200 }}
                className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center"
              >
                <Database size={28} className="text-neutral-300" />
              </motion.div>
              <p className="text-neutral-500 font-medium">No repositories found</p>
              <p className="text-sm text-neutral-400 mt-1">Try adjusting your filters or run a scan</p>
            </div>
          ) : (
            repos.map((repo, index) => (
              <RepoCard key={repo.id} repo={repo} index={index} />
            ))
          )}
        </div>
      </motion.div>
    </div>
  )
}
