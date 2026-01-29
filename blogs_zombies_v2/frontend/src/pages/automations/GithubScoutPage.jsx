// GitHub Scout Page - Updated with Functory Fit Score v2
import { useState, useEffect, useRef } from 'react'
import { motion, useInView, useMotionValue, animate } from 'framer-motion'
import {
  Github, Star, GitFork, TrendingUp, RefreshCw,
  Search, Filter, ExternalLink, Zap, Database, Clock,
  Tag, Code, X, Sparkles, Rocket,
  Image, Bot, MapPin, GitBranch, DollarSign, FileText, Wrench
} from 'lucide-react'
import { githubScoutApi } from '../../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

// Category icon mapping
const CATEGORY_ICONS = {
  media: Image,
  automation: Bot,
  geospatial: MapPin,
  devops: GitBranch,
  fintech: DollarSign,
  nlp_classic: FileText,
  utilities: Wrench
}

// Category color mapping
const CATEGORY_COLORS = {
  media: 'purple',
  automation: 'blue',
  geospatial: 'green',
  devops: 'orange',
  fintech: 'emerald',
  nlp_classic: 'indigo',
  utilities: 'slate'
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
function ScoreBadge({ score }) {
  const getColor = (s) => {
    if (s >= 80) return 'bg-emerald-100 text-emerald-700 border-emerald-200'
    if (s >= 60) return 'bg-blue-100 text-blue-700 border-blue-200'
    if (s >= 40) return 'bg-amber-100 text-amber-700 border-amber-200'
    return 'bg-neutral-100 text-neutral-600 border-neutral-200'
  }

  return (
    <span className={`px-2.5 py-1 rounded-lg text-sm font-semibold border ${getColor(score)}`}>
      {score.toFixed(1)}
    </span>
  )
}

// Functory Fit badge component
function FunctoryFitBadge({ score }) {
  const getColor = (s) => {
    if (s >= 70) return 'bg-gradient-to-r from-violet-500 to-purple-600 text-white'
    if (s >= 50) return 'bg-gradient-to-r from-blue-500 to-indigo-600 text-white'
    if (s >= 30) return 'bg-gradient-to-r from-amber-400 to-orange-500 text-white'
    return 'bg-neutral-200 text-neutral-600'
  }

  return (
    <div className={`flex items-center gap-1.5 px-2 py-1 rounded-lg text-xs font-semibold ${getColor(score)}`}>
      <Rocket size={12} />
      <span>Fit: {score.toFixed(0)}</span>
    </div>
  )
}

// Category badge component
function CategoryBadge({ category }) {
  const colorMap = {
    purple: 'bg-purple-100 text-purple-700 border-purple-200',
    blue: 'bg-blue-100 text-blue-700 border-blue-200',
    green: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    orange: 'bg-orange-100 text-orange-700 border-orange-200',
    emerald: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    indigo: 'bg-indigo-100 text-indigo-700 border-indigo-200',
    slate: 'bg-slate-100 text-slate-700 border-slate-200'
  }
  const Icon = CATEGORY_ICONS[category] || Tag
  const color = CATEGORY_COLORS[category] || 'slate'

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
                {repo.stars.toLocaleString()}
                {repo.stars_today > 0 && (
                  <span className="text-emerald-600 text-xs ml-1">+{repo.stars_today}</span>
                )}
              </span>
              <span className="flex items-center gap-1">
                <GitFork size={14} />
                {repo.forks.toLocaleString()}
              </span>
              {repo.language && (
                <span className="flex items-center gap-1">
                  <Code size={14} />
                  {repo.language}
                </span>
              )}
            </div>

            {/* API Categories */}
            {repo.api_categories && repo.api_categories.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-3">
                {repo.api_categories.slice(0, 3).map((cat) => (
                  <CategoryBadge key={cat} category={cat} />
                ))}
              </div>
            )}

            {/* Domain Tags */}
            {repo.domain_tags && repo.domain_tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {repo.domain_tags.slice(0, 4).map((tag) => (
                  <span
                    key={tag}
                    className="px-2 py-0.5 rounded-md bg-neutral-100 text-neutral-600 text-xs"
                  >
                    {tag}
                  </span>
                ))}
                {repo.domain_tags.length > 4 && (
                  <span className="px-2 py-0.5 rounded-md bg-neutral-100 text-neutral-400 text-xs">
                    +{repo.domain_tags.length - 4}
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Scores */}
          <div className="shrink-0 flex flex-col items-end gap-2">
            <ScoreBadge score={repo.score} />
            {repo.functory_fit_score > 0 && (
              <FunctoryFitBadge score={repo.functory_fit_score} />
            )}
            {repo.api_feasibility_score > 0 && (
              <span className="text-xs text-neutral-400">
                API: {repo.api_feasibility_score.toFixed(0)}%
              </span>
            )}
          </div>
        </div>
      </motion.a>
    </motion.div>
  )
}

// Category card component for the 7 categories
function CategoryCard({ category, isSelected, onClick, index }) {
  const Icon = CATEGORY_ICONS[category.id] || Tag
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  const bgColors = {
    purple: 'from-purple-500 to-purple-600',
    blue: 'from-blue-500 to-blue-600',
    green: 'from-emerald-500 to-emerald-600',
    orange: 'from-orange-500 to-orange-600',
    emerald: 'from-emerald-500 to-emerald-600',
    indigo: 'from-indigo-500 to-indigo-600',
    slate: 'from-slate-500 to-slate-600'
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
      {/* Background decoration */}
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

// Domain tag cloud component
function TagCloud({ tags, onTagClick, selectedTag }) {
  const maxCount = Math.max(...tags.map(t => t.count))

  return (
    <div className="flex flex-wrap gap-2">
      {tags.slice(0, 15).map((tag) => {
        const size = Math.max(0.75, (tag.count / maxCount) * 0.5 + 0.75)
        const isSelected = selectedTag === tag.tag

        return (
          <motion.button
            key={tag.tag}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => onTagClick(isSelected ? null : tag.tag)}
            className={`px-3 py-1.5 rounded-xl text-sm font-medium transition-all ${
              isSelected
                ? 'bg-black text-white'
                : 'bg-neutral-100 text-neutral-600 hover:bg-neutral-200'
            }`}
            style={{ fontSize: `${size}rem` }}
          >
            {tag.tag}
            <span className="ml-1.5 opacity-60">({tag.count})</span>
          </motion.button>
        )
      })}
    </div>
  )
}

export default function GithubScoutPage() {
  const [stats, setStats] = useState(null)
  const [repos, setRepos] = useState([])
  const [categories, setCategories] = useState([])
  const [domainTags, setDomainTags] = useState([])
  const [languages, setLanguages] = useState([])
  const [loading, setLoading] = useState(true)
  const [fetching, setFetching] = useState(false)

  // Filters
  const [search, setSearch] = useState('')
  const [selectedLanguage, setSelectedLanguage] = useState('')
  const [selectedCategory, setSelectedCategory] = useState(null)
  const [selectedTag, setSelectedTag] = useState(null)
  const [minScore, setMinScore] = useState(null)
  const [minFunctoryFit, setMinFunctoryFit] = useState(null)
  const [orderBy, setOrderBy] = useState('score')
  const [showFilters, setShowFilters] = useState(false)

  useEffect(() => {
    loadInitialData()
  }, [])

  useEffect(() => {
    loadRepos()
  }, [selectedLanguage, selectedCategory, selectedTag, minScore, minFunctoryFit, orderBy])

  const loadInitialData = async () => {
    try {
      const [statsRes, reposRes, catsRes, tagsRes, langsRes] = await Promise.all([
        githubScoutApi.getStats(),
        githubScoutApi.getRepos({ limit: 50 }),
        githubScoutApi.getCategories(),
        githubScoutApi.getDomainTags(),
        githubScoutApi.getLanguages(),
      ])
      setStats(statsRes.data)
      setRepos(reposRes.data)
      setCategories(catsRes.data)
      setDomainTags(tagsRes.data)
      setLanguages(langsRes.data)
    } catch (error) {
      console.error('Failed to load GitHub Scout data:', error)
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
      if (minFunctoryFit) params.min_functory_fit = minFunctoryFit
      if (search) params.search = search

      const res = await githubScoutApi.getRepos(params)
      let filteredRepos = res.data

      // Client-side tag filtering (since tags are JSON array in DB)
      if (selectedTag) {
        filteredRepos = filteredRepos.filter(r =>
          r.domain_tags && r.domain_tags.includes(selectedTag)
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

  const handleFetch = async (period = 'daily') => {
    setFetching(true)
    try {
      const res = await githubScoutApi.fetchTrending({ period, quick: true })
      if (res.data.success) {
        alert(`Successfully fetched ${period} trending repos!`)
        loadInitialData()
      } else {
        alert(`Fetch failed: ${res.data.error}`)
      }
    } catch (error) {
      alert('Fetch failed: ' + error.message)
    } finally {
      setFetching(false)
    }
  }

  const clearFilters = () => {
    setSearch('')
    setSelectedLanguage('')
    setSelectedCategory(null)
    setSelectedTag(null)
    setMinScore(null)
    setMinFunctoryFit(null)
    setOrderBy('score')
  }

  const hasActiveFilters = search || selectedLanguage || selectedCategory || selectedTag || minScore || minFunctoryFit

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
            <span className="text-sm font-medium text-neutral-500 uppercase tracking-wider">GitHub Scout</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-black tracking-tight">
            Trending Repos
          </h1>
          <p className="text-neutral-500 mt-2 text-lg">
            Discover high-potential GitHub repositories for API opportunities.
          </p>
        </motion.div>

        <div className="flex gap-3">
          <motion.button
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            whileHover={{ scale: 1.02, y: -2 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => handleFetch('daily')}
            disabled={fetching}
            className="btn btn-secondary h-12 px-6"
          >
            {fetching ? (
              <motion.div animate={{ rotate: 360 }} transition={{ duration: 1, repeat: Infinity, ease: "linear" }}>
                <RefreshCw size={18} />
              </motion.div>
            ) : (
              <RefreshCw size={18} />
            )}
            Daily
          </motion.button>
          <motion.button
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            whileHover={{ scale: 1.02, y: -2 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => handleFetch('weekly')}
            disabled={fetching}
            className="btn btn-primary h-12 px-6"
          >
            <Sparkles size={18} />
            Weekly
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
            title="Average Score"
            value={stats.average_score}
            subtitle="API feasibility"
            icon={TrendingUp}
            color="green"
            index={1}
            decimals={1}
          />
          <StatCard
            title="High Score"
            value={stats.high_score_repos}
            subtitle="Score >= 70"
            icon={Star}
            color="purple"
            index={2}
          />
          <StatCard
            title="Max Score"
            value={stats.max_score}
            subtitle="Best repo"
            icon={Zap}
            color="amber"
            index={3}
            decimals={1}
          />
        </div>
      )}

      {/* API Categories - 7 cards grid */}
      {categories.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.15 }}
        >
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
                <Zap size={20} className="text-white" />
              </div>
              <div>
                <h2 className="font-semibold text-lg text-black">API Categories</h2>
                <p className="text-xs text-neutral-400">Filter by API opportunity type</p>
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
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7 gap-3">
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
            <option value="score">Sort by Score</option>
            <option value="functory_fit_score">Sort by Functory Fit</option>
            <option value="stars">Sort by Stars</option>
            <option value="forks">Sort by Forks</option>
            <option value="last_updated">Sort by Updated</option>
          </select>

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
                  {languages.slice(0, 20).map((lang) => (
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
                  <option value="80">80+ (Excellent)</option>
                  <option value="70">70+ (High)</option>
                  <option value="60">60+ (Good)</option>
                  <option value="50">50+ (Average)</option>
                </select>
              </div>

              {/* Functory Fit Filter */}
              <div>
                <label className="text-sm font-medium text-neutral-500 mb-2 block">
                  <span className="flex items-center gap-1.5">
                    <Rocket size={14} className="text-violet-500" />
                    Functory Fit
                  </span>
                </label>
                <select
                  value={minFunctoryFit || ''}
                  onChange={(e) => setMinFunctoryFit(e.target.value ? Number(e.target.value) : null)}
                  className="h-10 px-3 rounded-lg border border-neutral-200 focus:border-black bg-white text-sm"
                >
                  <option value="">Any Fit</option>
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

      {/* Domain Tags */}
      {domainTags.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="card p-6"
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center">
              <Tag size={20} className="text-neutral-600" />
            </div>
            <div>
              <h2 className="font-semibold text-lg text-black">Domain Tags</h2>
              <p className="text-xs text-neutral-400">Click to filter by domain</p>
            </div>
          </div>
          <TagCloud
            tags={domainTags}
            onTagClick={setSelectedTag}
            selectedTag={selectedTag}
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
              <Github size={20} className="text-neutral-600" />
            </div>
            <div>
              <h2 className="font-semibold text-lg text-black">Repositories</h2>
              <p className="text-xs text-neutral-400">{repos.length} repos found</p>
            </div>
          </div>
          {stats?.last_fetch && (
            <div className="flex items-center gap-2 text-sm text-neutral-400">
              <Clock size={14} />
              Last fetch: {new Date(stats.last_fetch).toLocaleDateString()}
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
                <Github size={28} className="text-neutral-300" />
              </motion.div>
              <p className="text-neutral-500 font-medium">No repositories found</p>
              <p className="text-sm text-neutral-400 mt-1">Try adjusting your filters or fetch new trending repos</p>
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
