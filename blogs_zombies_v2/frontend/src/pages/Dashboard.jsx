import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView, useMotionValue, animate } from 'framer-motion'
import {
  Zap, FileText, CheckCircle, DollarSign,
  ArrowRight, RefreshCw, Newspaper, TrendingUp,
  Activity, Clock, Sparkles
} from 'lucide-react'
import { dashboardApi } from '../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

// Animated counter component
function AnimatedCounter({ value, duration = 2, prefix = '', suffix = '' }) {
  const ref = useRef(null)
  const motionValue = useMotionValue(0)
  const [displayValue, setDisplayValue] = useState(0)
  const isInView = useInView(ref, { once: true })

  useEffect(() => {
    if (isInView) {
      const controls = animate(motionValue, value, {
        duration,
        ease: EASE_OUT_EXPO,
        onUpdate: (latest) => setDisplayValue(Math.round(latest))
      })
      return controls.stop
    }
  }, [isInView, value, duration, motionValue])

  return <span ref={ref}>{prefix}{displayValue}{suffix}</span>
}

// Modern stat card with animation
function StatCard({ title, value, subtitle, icon: Icon, color, index = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  const colors = {
    blue: 'from-blue-500 to-blue-600',
    green: 'from-emerald-500 to-emerald-600',
    purple: 'from-violet-500 to-violet-600',
    amber: 'from-amber-500 to-amber-600',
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
      {/* Background gradient on hover */}
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-50 to-white opacity-0 group-hover:opacity-100 transition-opacity duration-500" />

      {/* Large background icon */}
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
          <motion.div
            animate={{ scale: [1, 1.2, 1] }}
            transition={{ duration: 2, repeat: Infinity, repeatDelay: 3 }}
            className="w-2 h-2 rounded-full bg-emerald-500"
          />
        </div>

        <div className="mt-4">
          <p className="text-sm font-medium text-neutral-500 mb-1">{title}</p>
          <p className="text-3xl font-bold text-black tracking-tight">
            {typeof value === 'number' ? (
              <AnimatedCounter value={value} />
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

// Blog card with modern design
function BlogCard({ blog, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, x: -20 }}
      animate={isInView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT_EXPO }}
    >
      <Link to={`/blog/${blog.domain}`}>
        <motion.div
          whileHover={{ x: 8 }}
          whileTap={{ scale: 0.98 }}
          className="flex items-center justify-between p-4 rounded-2xl hover:bg-neutral-100 transition-all duration-300 group cursor-pointer"
        >
          <div className="flex items-center gap-4">
            <motion.div
              whileHover={{ scale: 1.1, rotate: -5 }}
              className="w-10 h-10 rounded-xl bg-black flex items-center justify-center text-white font-bold text-sm group-hover:shadow-lg transition-shadow"
            >
              {blog.title.charAt(0)}
            </motion.div>
            <div>
              <h3 className="font-semibold text-black group-hover:text-black transition-colors">{blog.title}</h3>
              <p className="text-xs text-neutral-400">{blog.domain}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="text-right">
              <span className="text-lg font-bold text-black">{blog.posts_count}</span>
              <p className="text-xs text-neutral-400">articles</p>
            </div>
            <ArrowRight size={16} className="text-neutral-300 group-hover:text-black group-hover:translate-x-1 transition-all" />
          </div>
        </motion.div>
      </Link>
    </motion.div>
  )
}

// Article card with status badge
function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  const statusStyles = {
    published: 'badge-green',
    validated: 'badge-blue',
    draft: 'badge-gray',
    generating: 'badge-yellow',
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT_EXPO }}
    >
      <Link to={`/dashboard/articles/${article.id}`}>
        <motion.div
          whileHover={{ x: 8 }}
          whileTap={{ scale: 0.98 }}
          className="p-4 rounded-2xl hover:bg-neutral-100 transition-all duration-300 group"
        >
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-black truncate group-hover:text-black transition-colors">
                {article.title}
              </h3>
              <p className="text-sm text-neutral-400 mt-1">{article.blog_domain}</p>
            </div>
            <span className={`badge ${statusStyles[article.status] || 'badge-gray'} shrink-0`}>
              {article.status}
            </span>
          </div>
        </motion.div>
      </Link>
    </motion.div>
  )
}

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [blogs, setBlogs] = useState([])
  const [recentArticles, setRecentArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const [scraping, setScraping] = useState(false)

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
      setBlogs(blogsRes.data)
      setRecentArticles(articlesRes.data)
    } catch (error) {
      console.error('Failed to load dashboard data:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleScrape = async () => {
    setScraping(true)
    try {
      const res = await dashboardApi.triggerScrape()
      alert(`Scraped ${res.data.total_events} events from ${res.data.sources_scraped} sources`)
      loadData()
    } catch (error) {
      alert('Scraping failed: ' + error.message)
    } finally {
      setScraping(false)
    }
  }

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
            <motion.div
              animate={{ scale: [1, 1.1, 1] }}
              transition={{ duration: 2, repeat: Infinity }}
              className="w-2 h-2 rounded-full bg-emerald-500"
            />
            <span className="text-sm font-medium text-neutral-500 uppercase tracking-wider">Live Dashboard</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-black tracking-tight">
            Welcome back
          </h1>
          <p className="text-neutral-500 mt-2 text-lg">
            Here's what's happening with your blogs today.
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
              <Sparkles size={20} />
              Run Scraper
            </>
          )}
        </motion.button>
      </div>

      {/* Stats Grid */}
      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6">
          <StatCard
            title="Total Events"
            value={stats.total_events}
            subtitle={`${stats.events_today} scraped today`}
            icon={Activity}
            color="blue"
            index={0}
          />
          <StatCard
            title="Articles Generated"
            value={stats.total_articles}
            subtitle={`${stats.articles_today} generated today`}
            icon={FileText}
            color="green"
            index={1}
          />
          <StatCard
            title="Published"
            value={stats.published_articles}
            subtitle={`${stats.pending_articles} pending review`}
            icon={CheckCircle}
            color="purple"
            index={2}
          />
          <StatCard
            title="API Cost"
            value={`$${stats.total_cost_usd?.toFixed(2) || '0.00'}`}
            subtitle="Total spent on Claude"
            icon={DollarSign}
            color="amber"
            index={3}
          />
        </div>
      )}

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 md:gap-8">
        {/* Blogs Section */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.3, ease: EASE_OUT_EXPO }}
          className="card overflow-hidden"
        >
          <div className="p-6 border-b border-neutral-100 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center">
                <Newspaper size={20} className="text-neutral-600" />
              </div>
              <div>
                <h2 className="font-semibold text-lg text-black">Your Blogs</h2>
                <p className="text-xs text-neutral-400">{blogs.length} active blogs</p>
              </div>
            </div>
            <Link to="/dashboard/blogs">
              <motion.button
                whileHover={{ x: 4 }}
                className="text-sm font-medium text-neutral-500 hover:text-black flex items-center gap-1 transition-colors"
              >
                View all <ArrowRight size={14} />
              </motion.button>
            </Link>
          </div>
          <div className="p-2 max-h-[400px] overflow-y-auto">
            {blogs.slice(0, 6).map((blog, index) => (
              <BlogCard key={blog.domain} blog={blog} index={index} />
            ))}
          </div>
        </motion.div>

        {/* Recent Articles Section */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
          className="card overflow-hidden"
        >
          <div className="p-6 border-b border-neutral-100 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center">
                <FileText size={20} className="text-neutral-600" />
              </div>
              <div>
                <h2 className="font-semibold text-lg text-black">Recent Articles</h2>
                <p className="text-xs text-neutral-400">Latest generated content</p>
              </div>
            </div>
            <Link to="/dashboard/articles">
              <motion.button
                whileHover={{ x: 4 }}
                className="text-sm font-medium text-neutral-500 hover:text-black flex items-center gap-1 transition-colors"
              >
                View all <ArrowRight size={14} />
              </motion.button>
            </Link>
          </div>
          <div className="p-2">
            {recentArticles.length === 0 ? (
              <div className="p-12 text-center">
                <motion.div
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  transition={{ type: "spring", stiffness: 200 }}
                  className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center"
                >
                  <FileText size={28} className="text-neutral-300" />
                </motion.div>
                <p className="text-neutral-500 font-medium">No articles yet</p>
                <p className="text-sm text-neutral-400 mt-1">Run the pipeline to generate content</p>
              </div>
            ) : (
              recentArticles.map((article, index) => (
                <ArticleCard key={article.id} article={article} index={index} />
              ))
            )}
          </div>
        </motion.div>
      </div>

      {/* Quick Actions */}
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.5, ease: EASE_OUT_EXPO }}
        className="card p-6"
      >
        <h3 className="font-semibold text-lg text-black mb-4">Quick Actions</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <motion.button
            whileHover={{ scale: 1.02, y: -2 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleScrape}
            disabled={scraping}
            className="flex items-center gap-3 p-4 rounded-2xl bg-neutral-100 hover:bg-neutral-200 transition-all text-left"
          >
            <div className="w-10 h-10 rounded-xl bg-blue-500 flex items-center justify-center">
              <Zap size={18} className="text-white" />
            </div>
            <div>
              <p className="font-medium text-black">Scrape Sources</p>
              <p className="text-xs text-neutral-500">Fetch new events</p>
            </div>
          </motion.button>

          <Link to="/dashboard/events" className="block">
            <motion.div
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="flex items-center gap-3 p-4 rounded-2xl bg-neutral-100 hover:bg-neutral-200 transition-all"
            >
              <div className="w-10 h-10 rounded-xl bg-emerald-500 flex items-center justify-center">
                <TrendingUp size={18} className="text-white" />
              </div>
              <div>
                <p className="font-medium text-black">Classify Events</p>
                <p className="text-xs text-neutral-500">AI categorization</p>
              </div>
            </motion.div>
          </Link>

          <Link to="/dashboard/articles" className="block">
            <motion.div
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="flex items-center gap-3 p-4 rounded-2xl bg-neutral-100 hover:bg-neutral-200 transition-all"
            >
              <div className="w-10 h-10 rounded-xl bg-violet-500 flex items-center justify-center">
                <FileText size={18} className="text-white" />
              </div>
              <div>
                <p className="font-medium text-black">Manage Articles</p>
                <p className="text-xs text-neutral-500">Review & publish</p>
              </div>
            </motion.div>
          </Link>
        </div>
      </motion.div>
    </div>
  )
}
