import { useState, useEffect, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import { motion, useScroll, useTransform } from 'framer-motion'
import {
  ChevronLeft, Calendar, Clock, Share2, Twitter,
  Linkedin, Copy, Check, RefreshCw, ArrowUp
} from 'lucide-react'
import { blogApi } from '../../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

function ReadingProgress() {
  const { scrollYProgress } = useScroll()

  return (
    <motion.div
      style={{ scaleX: scrollYProgress }}
      className="fixed top-0 left-0 right-0 h-1 bg-black origin-left z-50"
    />
  )
}

function TableOfContents({ content }) {
  const [headings, setHeadings] = useState([])
  const [activeId, setActiveId] = useState('')

  useEffect(() => {
    // Extract h2 headings from content
    const matches = content?.match(/<h2[^>]*>(.*?)<\/h2>/gi) || []
    const extractedHeadings = matches.map((match, index) => {
      const text = match.replace(/<[^>]*>/g, '')
      const id = `heading-${index}`
      return { id, text }
    })
    setHeadings(extractedHeadings)
  }, [content])

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setActiveId(entry.target.id)
          }
        })
      },
      { rootMargin: '-100px 0px -50% 0px' }
    )

    headings.forEach(({ id }) => {
      const element = document.getElementById(id)
      if (element) observer.observe(element)
    })

    return () => observer.disconnect()
  }, [headings])

  if (headings.length < 2) return null

  return (
    <motion.nav
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.6, delay: 0.3 }}
      className="hidden xl:block fixed right-8 top-1/2 -translate-y-1/2 w-64"
    >
      <div className="p-6 bg-neutral-50 rounded-2xl border border-neutral-200">
        <h4 className="text-xs font-semibold text-neutral-400 uppercase tracking-wider mb-4">
          On this page
        </h4>
        <ul className="space-y-2">
          {headings.map(({ id, text }) => (
            <li key={id}>
              <a
                href={`#${id}`}
                className={`block text-sm py-1 transition-colors ${
                  activeId === id
                    ? 'text-black font-medium'
                    : 'text-neutral-400 hover:text-black'
                }`}
              >
                {text}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </motion.nav>
  )
}

function ShareButtons({ title, url }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(url)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const shareTwitter = () => {
    window.open(
      `https://twitter.com/intent/tweet?text=${encodeURIComponent(title)}&url=${encodeURIComponent(url)}`,
      '_blank'
    )
  }

  const shareLinkedIn = () => {
    window.open(
      `https://www.linkedin.com/shareArticle?mini=true&url=${encodeURIComponent(url)}&title=${encodeURIComponent(title)}`,
      '_blank'
    )
  }

  return (
    <div className="flex items-center gap-2">
      <motion.button
        whileHover={{ scale: 1.1 }}
        whileTap={{ scale: 0.95 }}
        onClick={shareTwitter}
        className="w-10 h-10 rounded-xl bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center transition-colors"
      >
        <Twitter size={18} />
      </motion.button>
      <motion.button
        whileHover={{ scale: 1.1 }}
        whileTap={{ scale: 0.95 }}
        onClick={shareLinkedIn}
        className="w-10 h-10 rounded-xl bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center transition-colors"
      >
        <Linkedin size={18} />
      </motion.button>
      <motion.button
        whileHover={{ scale: 1.1 }}
        whileTap={{ scale: 0.95 }}
        onClick={handleCopy}
        className="w-10 h-10 rounded-xl bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center transition-colors"
      >
        {copied ? <Check size={18} className="text-emerald-600" /> : <Copy size={18} />}
      </motion.button>
    </div>
  )
}

function ScrollToTop() {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const handleScroll = () => {
      setVisible(window.scrollY > 500)
    }
    window.addEventListener('scroll', handleScroll)
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <motion.button
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: visible ? 1 : 0, scale: visible ? 1 : 0.8 }}
      whileHover={{ scale: 1.1 }}
      whileTap={{ scale: 0.95 }}
      onClick={scrollToTop}
      className="fixed bottom-8 right-8 w-12 h-12 rounded-full bg-black text-white flex items-center justify-center shadow-lg z-40"
    >
      <ArrowUp size={20} />
    </motion.button>
  )
}

export default function BlogArticle() {
  const { domain, slug } = useParams()
  const [article, setArticle] = useState(null)
  const [loading, setLoading] = useState(true)
  const contentRef = useRef(null)

  useEffect(() => {
    loadArticle()
  }, [domain, slug])

  const loadArticle = async () => {
    try {
      const res = await blogApi.getArticle(domain, slug)
      setArticle(res.data)
    } catch (error) {
      console.error('Failed to load article:', error)
    } finally {
      setLoading(false)
    }
  }

  // Add IDs to headings for table of contents
  useEffect(() => {
    if (contentRef.current && article?.content_html) {
      const headings = contentRef.current.querySelectorAll('h2')
      headings.forEach((heading, index) => {
        heading.id = `heading-${index}`
      })
    }
  }, [article?.content_html])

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

  if (!article) {
    return (
      <div className="min-h-screen bg-white flex flex-col items-center justify-center">
        <h1 className="text-4xl font-bold text-black mb-4">Article Not Found</h1>
        <p className="text-neutral-500 mb-8">The article you're looking for doesn't exist.</p>
        <Link to={`/blog/${domain}`}>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="btn btn-primary"
          >
            <ChevronLeft size={18} />
            Back to Blog
          </motion.button>
        </Link>
      </div>
    )
  }

  const currentUrl = window.location.href

  return (
    <div className="min-h-screen bg-white">
      <ReadingProgress />
      <ScrollToTop />
      <TableOfContents content={article.content_html} />

      {/* Navigation */}
      <nav className="sticky top-0 z-40 bg-white/80 backdrop-blur-xl border-b border-neutral-200">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link to={`/blog/${domain}`}>
            <motion.button
              whileHover={{ x: -4 }}
              className="flex items-center gap-2 text-neutral-500 hover:text-black transition-colors"
            >
              <ChevronLeft size={18} />
              <span className="text-sm font-medium">Back to {domain}</span>
            </motion.button>
          </Link>
          <ShareButtons title={article.title} url={currentUrl} />
        </div>
      </nav>

      {/* Article Header */}
      <header className="pt-16 pb-12 border-b border-neutral-100">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
          >
            {/* Meta */}
            <div className="flex items-center gap-4 text-sm text-neutral-400 mb-6">
              <div className="flex items-center gap-1.5">
                <Calendar size={14} />
                <span>{new Date(article.published_at || article.created_at).toLocaleDateString('en-US', {
                  year: 'numeric',
                  month: 'long',
                  day: 'numeric'
                })}</span>
              </div>
              {article.reading_time && (
                <div className="flex items-center gap-1.5">
                  <Clock size={14} />
                  <span>{article.reading_time} min read</span>
                </div>
              )}
              {article.word_count && (
                <span>{article.word_count} words</span>
              )}
            </div>

            {/* Title */}
            <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold text-black tracking-tight leading-tight mb-6">
              {article.title}
            </h1>

            {/* Description */}
            {article.meta_description && (
              <p className="text-xl text-neutral-500 leading-relaxed">
                {article.meta_description}
              </p>
            )}
          </motion.div>
        </div>
      </header>

      {/* Article Content */}
      <article className="py-16">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            ref={contentRef}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2, ease: EASE_OUT_EXPO }}
            className="article-content"
            dangerouslySetInnerHTML={{ __html: article.content_html }}
          />
        </div>
      </article>

      {/* Author/CTA Section */}
      <section className="py-16 bg-neutral-50 border-t border-neutral-200">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            className="text-center"
          >
            <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-black flex items-center justify-center">
              <span className="text-2xl font-bold text-white">{domain.charAt(0).toUpperCase()}</span>
            </div>
            <h3 className="text-2xl font-bold text-black mb-2">{domain}</h3>
            <p className="text-neutral-500 mb-6">AI-generated content for developers</p>
            <Link to={`/blog/${domain}`}>
              <motion.button
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.98 }}
                className="btn btn-primary"
              >
                Read More Articles
              </motion.button>
            </Link>
          </motion.div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 border-t border-neutral-200">
        <div className="max-w-4xl mx-auto px-6 text-center">
          <p className="text-neutral-400 text-sm">
            Powered by <span className="font-semibold text-black">Blogs Zombies v2</span>
          </p>
        </div>
      </footer>
    </div>
  )
}
