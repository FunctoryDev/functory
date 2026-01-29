import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView } from 'framer-motion'
import {
  Newspaper, ArrowRight, Globe, Users, FileText,
  ExternalLink, RefreshCw, Search, Filter
} from 'lucide-react'
import { dashboardApi } from '../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

function BlogCard({ blog, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  // Generate a gradient based on domain
  const gradients = [
    'from-blue-500 to-indigo-600',
    'from-emerald-500 to-teal-600',
    'from-violet-500 to-purple-600',
    'from-amber-500 to-orange-600',
    'from-rose-500 to-pink-600',
    'from-cyan-500 to-blue-600',
    'from-fuchsia-500 to-pink-600',
    'from-lime-500 to-green-600',
    'from-red-500 to-rose-600',
    'from-indigo-500 to-violet-600',
  ]
  const gradient = gradients[index % gradients.length]

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.5, delay: index * 0.08, ease: EASE_OUT_EXPO }}
    >
      <motion.div
        whileHover={{ y: -8, transition: { duration: 0.3 } }}
        className="card card-hover overflow-hidden group"
      >
        {/* Header with gradient */}
        <div className={`h-24 bg-gradient-to-br ${gradient} relative overflow-hidden`}>
          <div className="absolute inset-0 bg-black/10" />
          <div className="absolute inset-0 opacity-30">
            <div className="absolute top-4 right-4 w-20 h-20 rounded-full bg-white/20 blur-2xl" />
            <div className="absolute bottom-0 left-4 w-32 h-16 rounded-full bg-white/10 blur-xl" />
          </div>
          <div className="absolute bottom-4 left-6">
            <motion.div
              whileHover={{ scale: 1.1, rotate: -5 }}
              className="w-12 h-12 rounded-2xl bg-white shadow-xl flex items-center justify-center"
            >
              <span className="text-xl font-bold text-black">{blog.title.charAt(0)}</span>
            </motion.div>
          </div>
        </div>

        {/* Content */}
        <div className="p-6">
          <div className="flex items-start justify-between gap-4 mb-4">
            <div>
              <h3 className="text-xl font-bold text-black tracking-tight group-hover:text-black transition-colors">
                {blog.title}
              </h3>
              <p className="text-sm text-neutral-400 mt-1">{blog.domain}</p>
            </div>
            <span className={`badge ${blog.status === 'active' ? 'badge-green' : 'badge-gray'}`}>
              {blog.status}
            </span>
          </div>

          <p className="text-neutral-500 text-sm leading-relaxed mb-4 line-clamp-2">
            {blog.tagline}
          </p>

          <div className="flex items-center gap-4 text-sm text-neutral-400 mb-6">
            <div className="flex items-center gap-1.5">
              <FileText size={14} />
              <span>{blog.posts_count} articles</span>
            </div>
            <div className="flex items-center gap-1.5">
              <Users size={14} />
              <span>{blog.target_audience?.split(' ').slice(0, 2).join(' ') || 'Developers'}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Link to={`/blog/${blog.domain}`} className="flex-1">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="w-full btn btn-primary py-2.5"
              >
                View Blog
                <ArrowRight size={16} />
              </motion.button>
            </Link>
            <motion.a
              href={`http://${blog.domain}`}
              target="_blank"
              rel="noopener noreferrer"
              whileHover={{ scale: 1.1 }}
              whileTap={{ scale: 0.95 }}
              className="p-2.5 rounded-xl bg-neutral-100 hover:bg-neutral-200 transition-colors"
            >
              <ExternalLink size={18} className="text-neutral-600" />
            </motion.a>
          </div>
        </div>
      </motion.div>
    </motion.div>
  )
}

export default function BlogsList() {
  const [blogs, setBlogs] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchQuery, setSearchQuery] = useState('')

  useEffect(() => {
    loadBlogs()
  }, [])

  const loadBlogs = async () => {
    try {
      const res = await dashboardApi.getBlogs()
      setBlogs(res.data)
    } catch (error) {
      console.error('Failed to load blogs:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredBlogs = blogs.filter(blog =>
    blog.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    blog.domain.toLowerCase().includes(searchQuery.toLowerCase()) ||
    blog.topic?.toLowerCase().includes(searchQuery.toLowerCase())
  )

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
              <Newspaper size={20} className="text-white" />
            </div>
            <span className="text-sm font-medium text-neutral-500 uppercase tracking-wider">Blog Network</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-black tracking-tight">
            Your Blogs
          </h1>
          <p className="text-neutral-500 mt-2 text-lg">
            {blogs.length} blogs generating automated content
          </p>
        </motion.div>

        {/* Search */}
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.4, delay: 0.2 }}
          className="relative w-full md:w-80"
        >
          <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
          <input
            type="text"
            placeholder="Search blogs..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="input pl-11"
          />
        </motion.div>
      </div>

      {/* Stats Summary */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
        className="grid grid-cols-2 md:grid-cols-4 gap-4"
      >
        <div className="card p-4 text-center">
          <p className="text-3xl font-bold text-black">{blogs.length}</p>
          <p className="text-sm text-neutral-500">Total Blogs</p>
        </div>
        <div className="card p-4 text-center">
          <p className="text-3xl font-bold text-black">{blogs.filter(b => b.status === 'active').length}</p>
          <p className="text-sm text-neutral-500">Active</p>
        </div>
        <div className="card p-4 text-center">
          <p className="text-3xl font-bold text-black">{blogs.reduce((acc, b) => acc + b.posts_count, 0)}</p>
          <p className="text-sm text-neutral-500">Total Articles</p>
        </div>
        <div className="card p-4 text-center">
          <p className="text-3xl font-bold text-black">4h</p>
          <p className="text-sm text-neutral-500">Update Cycle</p>
        </div>
      </motion.div>

      {/* Blogs Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {filteredBlogs.map((blog, index) => (
          <BlogCard key={blog.domain} blog={blog} index={index} />
        ))}
      </div>

      {filteredBlogs.length === 0 && (
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-center py-16"
        >
          <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center">
            <Search size={28} className="text-neutral-300" />
          </div>
          <p className="text-neutral-500 font-medium">No blogs found</p>
          <p className="text-sm text-neutral-400 mt-1">Try a different search term</p>
        </motion.div>
      )}
    </div>
  )
}
