import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView, useScroll, useTransform } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, ChevronRight,
  RefreshCw, Rss, ExternalLink
} from 'lucide-react'
import { blogApi } from '../../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

// Hero section with parallax
function BlogHero({ blog }) {
  const heroRef = useRef(null)
  const { scrollYProgress } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"]
  })

  const y = useTransform(scrollYProgress, [0, 1], [0, 150])
  const opacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  return (
    <section ref={heroRef} className="relative min-h-[60vh] md:min-h-[70vh] flex items-center justify-center overflow-hidden bg-black text-white">
      {/* Animated background */}
      <div className="absolute inset-0">
        <motion.div
          animate={{
            scale: [1, 1.2, 1],
            opacity: [0.1, 0.2, 0.1]
          }}
          transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
          className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-white/10 blur-[100px] rounded-full"
        />
        <div
          className="absolute inset-0 opacity-[0.03]"
          style={{
            backgroundImage: `linear-gradient(to right, white 1px, transparent 1px), linear-gradient(to bottom, white 1px, transparent 1px)`,
            backgroundSize: '40px 40px'
          }}
        />
      </div>

      <motion.div style={{ y, opacity }} className="relative z-10 max-w-4xl mx-auto px-6 text-center">
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
        >
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2, duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full border border-white/20 bg-white/5 backdrop-blur-xl mb-8"
          >
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span className="text-sm text-white/80">AI-Powered Content</span>
          </motion.div>

          {/* Title */}
          <h1 className="text-5xl md:text-7xl lg:text-8xl font-bold tracking-tight mb-6">
            {blog?.title || blog?.domain?.split('.')[0] || 'Blog'}
          </h1>

          {/* Tagline */}
          <p className="text-xl md:text-2xl text-white/60 max-w-2xl mx-auto mb-8">
            {blog?.tagline || 'Automated content for developers'}
          </p>

          {/* CTA */}
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <motion.a
              href="#articles"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="px-8 py-4 rounded-full bg-white text-black font-semibold flex items-center gap-2 shadow-[0_0_60px_-10px_rgba(255,255,255,0.4)]"
            >
              Read Articles
              <ArrowRight size={18} />
            </motion.a>
            {blog?.domain && (
              <motion.a
                href={`http://${blog.domain}`}
                target="_blank"
                rel="noopener noreferrer"
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="px-8 py-4 rounded-full border border-white/20 text-white font-medium flex items-center gap-2 hover:bg-white/5 transition-colors"
              >
                <ExternalLink size={16} />
                Visit Domain
              </motion.a>
            )}
          </div>
        </motion.div>
      </motion.div>
    </section>
  )
}

// Article card component
function ArticleCard({ article, index, featured = false }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  if (featured) {
    return (
      <motion.div
        ref={ref}
        initial={{ opacity: 0, y: 50 }}
        animate={isInView ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
      >
        <Link to={`${article.slug}`}>
          <motion.article
            whileHover={{ y: -8 }}
            className="bg-white rounded-3xl border border-neutral-200 overflow-hidden shadow-sm hover:shadow-xl transition-all duration-500 group"
          >
            <div className="h-48 md:h-64 bg-gradient-to-br from-neutral-900 to-neutral-800 relative">
              <div className="absolute inset-0 bg-gradient-to-t from-black/50 to-transparent" />
              <div className="absolute bottom-6 left-6 right-6">
                <span className="inline-block px-3 py-1 rounded-full text-xs font-medium bg-black text-white mb-3">Featured</span>
                <h2 className="text-2xl md:text-3xl font-bold text-white leading-tight">
                  {article.title}
                </h2>
              </div>
            </div>
            <div className="p-6">
              <p className="text-neutral-500 mb-4 line-clamp-2">
                {article.meta_description || 'Click to read this article...'}
              </p>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4 text-sm text-neutral-400">
                  <div className="flex items-center gap-1">
                    <Calendar size={14} />
                    <span>{new Date(article.published_at || article.created_at).toLocaleDateString()}</span>
                  </div>
                  {article.reading_time && (
                    <div className="flex items-center gap-1">
                      <Clock size={14} />
                      <span>{article.reading_time} min read</span>
                    </div>
                  )}
                </div>
                <ChevronRight size={18} className="text-neutral-300 group-hover:text-black group-hover:translate-x-1 transition-all" />
              </div>
            </div>
          </motion.article>
        </Link>
      </motion.div>
    )
  }

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: EASE_OUT_EXPO }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -4, x: 4 }}
          whileTap={{ scale: 0.99 }}
          className="bg-white rounded-3xl border border-neutral-200 p-6 shadow-sm hover:shadow-lg transition-all duration-300 group"
        >
          <div className="flex items-start gap-4">
            <div className="w-12 h-12 rounded-2xl bg-neutral-100 flex items-center justify-center shrink-0 group-hover:bg-black group-hover:text-white transition-all duration-300">
              <span className="text-lg font-bold">{(index + 1).toString().padStart(2, '0')}</span>
            </div>
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-lg text-black mb-2 group-hover:text-black transition-colors line-clamp-2">
                {article.title}
              </h3>
              <p className="text-neutral-500 text-sm mb-3 line-clamp-2">
                {article.meta_description || 'Click to read...'}
              </p>
              <div className="flex items-center gap-4 text-xs text-neutral-400">
                <div className="flex items-center gap-1">
                  <Calendar size={12} />
                  <span>{new Date(article.published_at || article.created_at).toLocaleDateString()}</span>
                </div>
                {article.reading_time && (
                  <div className="flex items-center gap-1">
                    <Clock size={12} />
                    <span>{article.reading_time} min</span>
                  </div>
                )}
              </div>
            </div>
            <ArrowRight size={18} className="text-neutral-300 group-hover:text-black group-hover:translate-x-1 transition-all shrink-0" />
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

export default function GenericBlog({ domain }) {
  const [blog, setBlog] = useState(null)
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadData()
  }, [domain])

  const loadData = async () => {
    try {
      const res = await blogApi.getArticles(domain, { limit: 50 })
      setArticles(res.data.articles || res.data || [])
      setBlog(res.data.blog || { domain, title: domain.split('.')[0] })
    } catch (error) {
      console.error('Failed to load blog:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-white flex items-center justify-center">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
        >
          <RefreshCw size={32} className="text-neutral-300" />
        </motion.div>
      </div>
    )
  }

  const featuredArticle = articles[0]
  const otherArticles = articles.slice(1)

  return (
    <div className="min-h-screen bg-white">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 bg-black/80 backdrop-blur-xl border-b border-white/10">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link to="/dashboard" className="flex items-center gap-2 text-white/80 hover:text-white transition-colors">
            <ChevronRight size={16} className="rotate-180" />
            <span className="text-sm font-medium">Back to Dashboard</span>
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <BlogHero blog={blog} />

      {/* Articles Section */}
      <section id="articles" className="py-20 md:py-32">
        <div className="max-w-6xl mx-auto px-6">
          {/* Section Header */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            className="mb-16"
          >
            <h2 className="text-4xl md:text-5xl font-bold text-black tracking-tight mb-4">
              Latest Articles
            </h2>
            <p className="text-neutral-500 text-lg">
              {articles.length} articles published and counting
            </p>
          </motion.div>

          {articles.length === 0 ? (
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="text-center py-20"
            >
              <div className="w-20 h-20 mx-auto mb-6 rounded-3xl bg-neutral-100 flex items-center justify-center">
                <Rss size={32} className="text-neutral-300" />
              </div>
              <h3 className="text-xl font-semibold text-black mb-2">No articles yet</h3>
              <p className="text-neutral-500">
                Content is being generated. Check back soon!
              </p>
            </motion.div>
          ) : (
            <div className="space-y-8">
              {/* Featured Article */}
              {featuredArticle && (
                <ArticleCard article={featuredArticle} index={0} featured />
              )}

              {/* Other Articles Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {otherArticles.map((article, index) => (
                  <ArticleCard key={article.slug || article.id} article={article} index={index} />
                ))}
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-neutral-50 border-t border-neutral-200 py-12">
        <div className="max-w-6xl mx-auto px-6 text-center">
          <p className="text-neutral-500 text-sm">
            Powered by <span className="font-semibold text-black">Blogs Zombies v2</span> - AI Content Generation
          </p>
        </div>
      </footer>
    </div>
  )
}
