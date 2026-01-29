import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView, AnimatePresence } from 'framer-motion'
import {
  FileText, ArrowRight, Calendar, Eye, CheckCircle,
  RefreshCw, Search, Filter, Clock, X, ChevronDown
} from 'lucide-react'
import { dashboardApi } from '../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

const statusConfig = {
  published: { label: 'Published', class: 'badge-green', icon: CheckCircle },
  validated: { label: 'Validated', class: 'badge-blue', icon: Eye },
  draft: { label: 'Draft', class: 'badge-gray', icon: FileText },
  generating: { label: 'Generating', class: 'badge-yellow', icon: Clock },
  failed: { label: 'Failed', class: 'badge-red', icon: X },
}

function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })
  const status = statusConfig[article.status] || statusConfig.draft

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT_EXPO }}
    >
      <Link to={`/dashboard/articles/${article.id}`}>
        <motion.div
          whileHover={{ y: -4, x: 4 }}
          whileTap={{ scale: 0.99 }}
          className="card card-hover p-6 group cursor-pointer"
        >
          <div className="flex items-start gap-4">
            {/* Icon */}
            <motion.div
              whileHover={{ scale: 1.1, rotate: -5 }}
              className="w-12 h-12 rounded-2xl bg-neutral-100 flex items-center justify-center shrink-0 group-hover:bg-black group-hover:text-white transition-all duration-300"
            >
              <FileText size={20} />
            </motion.div>

            {/* Content */}
            <div className="flex-1 min-w-0">
              <div className="flex items-start justify-between gap-4 mb-2">
                <h3 className="font-semibold text-black text-lg leading-tight group-hover:text-black transition-colors line-clamp-2">
                  {article.title}
                </h3>
                <span className={`badge ${status.class} shrink-0`}>
                  {status.label}
                </span>
              </div>

              <p className="text-neutral-500 text-sm mb-4 line-clamp-2">
                {article.meta_description || 'No description available'}
              </p>

              <div className="flex items-center gap-4 text-xs text-neutral-400">
                <div className="flex items-center gap-1.5">
                  <span className="w-5 h-5 rounded-md bg-black text-white flex items-center justify-center text-[10px] font-bold">
                    {article.blog_domain?.charAt(0).toUpperCase() || 'B'}
                  </span>
                  <span className="truncate max-w-[120px]">{article.blog_domain}</span>
                </div>
                <div className="flex items-center gap-1">
                  <Calendar size={12} />
                  <span>{new Date(article.created_at).toLocaleDateString()}</span>
                </div>
                {article.word_count && (
                  <div className="flex items-center gap-1">
                    <FileText size={12} />
                    <span>{article.word_count} words</span>
                  </div>
                )}
              </div>
            </div>

            {/* Arrow */}
            <ArrowRight size={18} className="text-neutral-300 group-hover:text-black group-hover:translate-x-1 transition-all shrink-0 mt-1" />
          </div>
        </motion.div>
      </Link>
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
              <div className="p-2">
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

export default function ArticlesList() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [blogFilter, setBlogFilter] = useState('')
  const [blogs, setBlogs] = useState([])

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      const [articlesRes, blogsRes] = await Promise.all([
        dashboardApi.getArticles({ limit: 100 }),
        dashboardApi.getBlogs(),
      ])
      setArticles(articlesRes.data)
      setBlogs(blogsRes.data)
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredArticles = articles.filter(article => {
    const matchesSearch = !searchQuery ||
      article.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      article.blog_domain?.toLowerCase().includes(searchQuery.toLowerCase())
    const matchesStatus = !statusFilter || article.status === statusFilter
    const matchesBlog = !blogFilter || article.blog_domain === blogFilter
    return matchesSearch && matchesStatus && matchesBlog
  })

  const statusOptions = Object.entries(statusConfig).map(([value, config]) => ({
    value,
    label: config.label
  }))

  const blogOptions = blogs.map(blog => ({
    value: blog.domain,
    label: blog.title
  }))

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
              <FileText size={20} className="text-white" />
            </div>
            <span className="text-sm font-medium text-neutral-500 uppercase tracking-wider">Content Library</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-black tracking-tight">
            Articles
          </h1>
          <p className="text-neutral-500 mt-2 text-lg">
            {articles.length} articles generated across all blogs
          </p>
        </motion.div>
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
            placeholder="Search articles..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="input pl-11"
          />
        </div>

        <div className="flex gap-3">
          <FilterDropdown
            label="Status"
            options={statusOptions}
            value={statusFilter}
            onChange={setStatusFilter}
          />
          <FilterDropdown
            label="Blog"
            options={blogOptions}
            value={blogFilter}
            onChange={setBlogFilter}
          />
        </div>
      </motion.div>

      {/* Stats */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
        className="grid grid-cols-2 md:grid-cols-5 gap-4"
      >
        {Object.entries(statusConfig).map(([key, config]) => {
          const count = articles.filter(a => a.status === key).length
          return (
            <motion.button
              key={key}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setStatusFilter(statusFilter === key ? '' : key)}
              className={`card p-4 text-center transition-all ${statusFilter === key ? 'ring-2 ring-black' : ''}`}
            >
              <p className="text-2xl font-bold text-black">{count}</p>
              <p className="text-xs text-neutral-500">{config.label}</p>
            </motion.button>
          )
        })}
      </motion.div>

      {/* Articles List */}
      <div className="space-y-4">
        {filteredArticles.map((article, index) => (
          <ArticleCard key={article.id} article={article} index={index} />
        ))}
      </div>

      {filteredArticles.length === 0 && (
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-center py-16"
        >
          <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center">
            <FileText size={28} className="text-neutral-300" />
          </div>
          <p className="text-neutral-500 font-medium">No articles found</p>
          <p className="text-sm text-neutral-400 mt-1">
            {searchQuery || statusFilter || blogFilter
              ? 'Try different filters'
              : 'Run the pipeline to generate content'}
          </p>
        </motion.div>
      )}
    </div>
  )
}
