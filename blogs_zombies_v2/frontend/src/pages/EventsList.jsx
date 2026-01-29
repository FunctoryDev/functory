import { useState, useEffect, useRef } from 'react'
import { motion, useInView, AnimatePresence } from 'framer-motion'
import {
  Rss, ArrowRight, Calendar, ExternalLink, Play,
  RefreshCw, Search, Filter, ChevronDown, Sparkles
} from 'lucide-react'
import { dashboardApi } from '../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

const sourceConfig = {
  hacker_news: { label: 'Hacker News', color: 'from-orange-500 to-red-500' },
  github_trending: { label: 'GitHub Trending', color: 'from-gray-700 to-gray-900' },
  github_releases: { label: 'GitHub Releases', color: 'from-purple-500 to-indigo-600' },
  product_hunt: { label: 'Product Hunt', color: 'from-amber-500 to-orange-500' },
  reddit: { label: 'Reddit', color: 'from-red-500 to-orange-400' },
  stack_overflow: { label: 'Stack Overflow', color: 'from-amber-500 to-yellow-500' },
  rss_feeds: { label: 'RSS', color: 'from-blue-500 to-cyan-500' },
}

function EventCard({ event, index, onClassify }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })
  const [classifying, setClassifying] = useState(false)

  const source = sourceConfig[event.source] || { label: event.source, color: 'from-neutral-500 to-neutral-600' }

  const handleClassify = async () => {
    setClassifying(true)
    try {
      await onClassify(event.id)
    } finally {
      setClassifying(false)
    }
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT_EXPO }}
    >
      <motion.div
        whileHover={{ y: -4, x: 4 }}
        className="card card-hover p-6 group"
      >
        <div className="flex items-start gap-4">
          {/* Source Badge */}
          <div className={`w-12 h-12 rounded-2xl bg-gradient-to-br ${source.color} flex items-center justify-center shrink-0`}>
            <Rss size={20} className="text-white" />
          </div>

          {/* Content */}
          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-4 mb-2">
              <h3 className="font-semibold text-black text-lg leading-tight line-clamp-2 group-hover:text-black transition-colors">
                {event.title}
              </h3>
              <span className={`badge bg-gradient-to-r ${source.color} text-white shrink-0`}>
                {source.label}
              </span>
            </div>

            {event.description && (
              <p className="text-neutral-500 text-sm mb-4 line-clamp-2">
                {event.description}
              </p>
            )}

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4 text-xs text-neutral-400">
                <div className="flex items-center gap-1">
                  <Calendar size={12} />
                  <span>{new Date(event.scraped_at).toLocaleDateString()}</span>
                </div>
                {event.score && (
                  <span className="font-medium">Score: {event.score}</span>
                )}
                {event.is_classified && (
                  <span className="badge badge-green text-xs">Classified</span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {event.url && (
                  <motion.a
                    href={event.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={(e) => e.stopPropagation()}
                    className="w-8 h-8 rounded-lg bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center transition-colors"
                  >
                    <ExternalLink size={14} className="text-neutral-600" />
                  </motion.a>
                )}
                {!event.is_classified && (
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={handleClassify}
                    disabled={classifying}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-black text-white text-xs font-medium hover:bg-neutral-800 transition-colors disabled:opacity-50"
                  >
                    {classifying ? (
                      <RefreshCw size={12} className="animate-spin" />
                    ) : (
                      <Sparkles size={12} />
                    )}
                    Classify
                  </motion.button>
                )}
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  )
}

function FilterDropdown({ label, options, value, onChange }) {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <div className="relative">
      <motion.button
        whileTap={{ scale: 0.98 }}
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-neutral-100 hover:bg-neutral-200 transition-colors text-sm font-medium"
      >
        <Filter size={16} />
        {label}: {value || 'All'}
        <ChevronDown size={14} className={`transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </motion.button>

      <AnimatePresence>
        {isOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 z-10"
              onClick={() => setIsOpen(false)}
            />
            <motion.div
              initial={{ opacity: 0, y: -10, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -10, scale: 0.95 }}
              transition={{ duration: 0.2 }}
              className="absolute top-full left-0 mt-2 w-48 bg-white rounded-xl border border-neutral-200 shadow-xl z-20 overflow-hidden"
            >
              <div className="p-2 max-h-64 overflow-y-auto">
                <button
                  onClick={() => { onChange(''); setIsOpen(false); }}
                  className={`w-full text-left px-3 py-2 rounded-lg text-sm ${!value ? 'bg-black text-white' : 'hover:bg-neutral-100'}`}
                >
                  All
                </button>
                {options.map((opt) => (
                  <button
                    key={opt.value}
                    onClick={() => { onChange(opt.value); setIsOpen(false); }}
                    className={`w-full text-left px-3 py-2 rounded-lg text-sm ${value === opt.value ? 'bg-black text-white' : 'hover:bg-neutral-100'}`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function EventsList() {
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [scraping, setScraping] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')
  const [classifiedFilter, setClassifiedFilter] = useState('')

  useEffect(() => {
    loadEvents()
  }, [])

  const loadEvents = async () => {
    try {
      const res = await dashboardApi.getEvents({ limit: 100 })
      setEvents(res.data)
    } catch (error) {
      console.error('Failed to load events:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleScrape = async () => {
    setScraping(true)
    try {
      const res = await dashboardApi.triggerScrape()
      alert(`Scraped ${res.data.total_events} events from ${res.data.sources_scraped} sources`)
      loadEvents()
    } catch (error) {
      alert('Scraping failed: ' + error.message)
    } finally {
      setScraping(false)
    }
  }

  const handleClassify = async (eventId) => {
    try {
      await dashboardApi.classifyEvent(eventId)
      loadEvents()
    } catch (error) {
      alert('Classification failed: ' + error.message)
    }
  }

  const filteredEvents = events.filter(event => {
    const matchesSearch = !searchQuery ||
      event.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      event.description?.toLowerCase().includes(searchQuery.toLowerCase())
    const matchesSource = !sourceFilter || event.source === sourceFilter
    const matchesClassified = !classifiedFilter ||
      (classifiedFilter === 'yes' && event.is_classified) ||
      (classifiedFilter === 'no' && !event.is_classified)
    return matchesSearch && matchesSource && matchesClassified
  })

  const sourceOptions = Object.entries(sourceConfig).map(([value, config]) => ({
    value,
    label: config.label
  }))

  const classifiedOptions = [
    { value: 'yes', label: 'Classified' },
    { value: 'no', label: 'Not Classified' },
  ]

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
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        >
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-xl bg-black flex items-center justify-center">
              <Rss size={20} className="text-white" />
            </div>
            <span className="text-sm font-medium text-neutral-500 uppercase tracking-wider">Content Pipeline</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-black tracking-tight">
            Scraped Events
          </h1>
          <p className="text-neutral-500 mt-2 text-lg">
            {events.length} events from {Object.keys(sourceConfig).length} sources
          </p>
        </motion.div>

        <motion.button
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.4, delay: 0.2 }}
          whileHover={{ scale: 1.02, y: -2 }}
          whileTap={{ scale: 0.98 }}
          onClick={handleScrape}
          disabled={scraping}
          className="btn btn-primary h-14 px-8"
        >
          {scraping ? (
            <>
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
              >
                <RefreshCw size={20} />
              </motion.div>
              Scraping...
            </>
          ) : (
            <>
              <Play size={20} />
              Scrape Sources
            </>
          )}
        </motion.button>
      </div>

      {/* Filters */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.1, ease: EASE_OUT_EXPO }}
        className="flex flex-col sm:flex-row gap-4"
      >
        <div className="relative flex-1">
          <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
          <input
            type="text"
            placeholder="Search events..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="input pl-11"
          />
        </div>

        <div className="flex gap-3">
          <FilterDropdown
            label="Source"
            options={sourceOptions}
            value={sourceFilter}
            onChange={setSourceFilter}
          />
          <FilterDropdown
            label="Status"
            options={classifiedOptions}
            value={classifiedFilter}
            onChange={setClassifiedFilter}
          />
        </div>
      </motion.div>

      {/* Source Stats */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
        className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3"
      >
        {Object.entries(sourceConfig).map(([key, config]) => {
          const count = events.filter(e => e.source === key).length
          return (
            <motion.button
              key={key}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setSourceFilter(sourceFilter === key ? '' : key)}
              className={`card p-3 text-center transition-all ${sourceFilter === key ? 'ring-2 ring-black' : ''}`}
            >
              <div className={`w-8 h-8 mx-auto mb-2 rounded-lg bg-gradient-to-br ${config.color} flex items-center justify-center`}>
                <Rss size={14} className="text-white" />
              </div>
              <p className="text-lg font-bold text-black">{count}</p>
              <p className="text-[10px] text-neutral-500 truncate">{config.label}</p>
            </motion.button>
          )
        })}
      </motion.div>

      {/* Events List */}
      <div className="space-y-4">
        {filteredEvents.map((event, index) => (
          <EventCard
            key={event.id}
            event={event}
            index={index}
            onClassify={handleClassify}
          />
        ))}
      </div>

      {filteredEvents.length === 0 && (
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-center py-16"
        >
          <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center">
            <Rss size={28} className="text-neutral-300" />
          </div>
          <p className="text-neutral-500 font-medium">No events found</p>
          <p className="text-sm text-neutral-400 mt-1">
            {searchQuery || sourceFilter || classifiedFilter
              ? 'Try different filters'
              : 'Run the scraper to fetch events'}
          </p>
        </motion.div>
      )}
    </div>
  )
}
