import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Server, Box, GitBranch,
  Terminal, ChevronRight, Minus
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// SimpleLessOps Design System - Ultra Minimal B&W
const theme = {
  black: '#000000',
  white: '#FFFFFF',
  border: '#EDEDED',
  accent: '#4A5CFF',
}

// Minimal Infrastructure Illustration
function InfraIllustration() {
  return (
    <motion.svg
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1, delay: 0.5 }}
      viewBox="0 0 400 120"
      className="w-full max-w-md mx-auto"
    >
      {/* Three simple nodes */}
      {[
        { x: 60, label: 'Build' },
        { x: 200, label: 'Ship' },
        { x: 340, label: 'Run' },
      ].map((node, i) => (
        <motion.g key={i}>
          <motion.circle
            cx={node.x}
            cy={60}
            r="24"
            fill="none"
            stroke={theme.black}
            strokeWidth="1"
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ delay: 0.6 + i * 0.2, duration: 0.4 }}
          />
          <motion.text
            x={node.x}
            y={100}
            textAnchor="middle"
            fill={theme.black}
            fontSize="12"
            fontWeight="500"
            opacity="0.4"
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.4 }}
            transition={{ delay: 0.8 + i * 0.2 }}
          >
            {node.label}
          </motion.text>
        </motion.g>
      ))}
      {/* Connecting lines */}
      <motion.line
        x1="84" y1="60" x2="176" y2="60"
        stroke={theme.black}
        strokeWidth="1"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ delay: 1.2, duration: 0.4 }}
      />
      <motion.line
        x1="224" y1="60" x2="316" y2="60"
        stroke={theme.black}
        strokeWidth="1"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ delay: 1.4, duration: 0.4 }}
      />
    </motion.svg>
  )
}

// Minimal Article Card
function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.08, ease: EASE_OUT }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -2, transition: { duration: 0.15 } }}
          className="group py-8 border-b border-[#EDEDED] hover:bg-black/[0.01] transition-colors duration-150"
        >
          <div className="flex items-start justify-between gap-8">
            <div className="flex-1">
              <h3 className="text-xl md:text-2xl font-medium text-black mb-3 group-hover:text-[#4A5CFF] transition-colors duration-150" style={{ fontFamily: "'Inter', sans-serif" }}>
                {article.title}
              </h3>
              <p className="text-black/40 text-sm leading-relaxed line-clamp-2 max-w-2xl">
                {article.meta_description || 'Simplify your infrastructure...'}
              </p>
            </div>
            <div className="flex flex-col items-end gap-2 shrink-0">
              <div className="flex items-center gap-4 text-xs text-black/30">
                <span className="flex items-center gap-1">
                  <Calendar size={12} />
                  {new Date(article.published_at || article.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                </span>
                {article.reading_time && (
                  <span className="flex items-center gap-1">
                    <Clock size={12} />
                    {article.reading_time}m
                  </span>
                )}
              </div>
              <ArrowRight size={16} className="text-black/20 group-hover:text-[#4A5CFF] group-hover:translate-x-1 transition-all duration-150 mt-2" />
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Tool Logo (minimal)
function ToolLogo({ name, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      whileInView={{ opacity: 1 }}
      viewport={{ once: true }}
      transition={{ duration: 0.3, delay }}
      className="px-4 py-2 text-sm font-medium text-black/30 hover:text-black transition-colors duration-150 cursor-default"
      style={{ fontFamily: "'Inter', sans-serif" }}
    >
      {name}
    </motion.div>
  )
}

export default function SimpleLessOps() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const heroRef = useRef(null)
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] })
  const heroOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  useEffect(() => {
    loadArticles()
  }, [])

  const loadArticles = async () => {
    try {
      const res = await blogApi.getArticles('simplelessops.com', { limit: 10 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-white" style={{ fontFamily: "'Inter', sans-serif" }}>
      {/* Hero Section - Ultra Clean */}
      <section ref={heroRef} className="min-h-[80vh] flex items-center justify-center relative">
        <motion.div style={{ opacity: heroOpacity }} className="max-w-4xl mx-auto px-6 text-center">
          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="text-5xl md:text-6xl lg:text-7xl font-medium text-black mb-6 tracking-tight"
          >
            Less Ops.
            <br />
            <span className="text-black/40">More Shipping.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            className="text-lg text-black/40 max-w-md mx-auto mb-12"
          >
            Clean infrastructure insights for modern developers.
          </motion.p>

          {/* CTA Buttons */}
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
            className="flex flex-col sm:flex-row items-center justify-center gap-4"
          >
            <motion.a
              href="#articles"
              whileHover={{ y: -1 }}
              whileTap={{ scale: 0.99 }}
              className="px-8 py-4 bg-black text-white font-medium rounded-lg hover:bg-black/90 transition-colors duration-150"
            >
              Start Reading
            </motion.a>
            <motion.a
              href="#manifesto"
              whileHover={{ y: -1 }}
              whileTap={{ scale: 0.99 }}
              className="px-8 py-4 border border-[#EDEDED] text-black/60 font-medium rounded-lg hover:border-black/20 hover:text-black transition-all duration-150"
            >
              Minimalist Ops Guide
            </motion.a>
          </motion.div>

          {/* Infrastructure Illustration */}
          <div className="mt-20">
            <InfraIllustration />
          </div>
        </motion.div>
      </section>

      {/* Articles Section */}
      <section id="articles" className="py-24 border-t border-[#EDEDED]">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-2xl font-medium text-black mb-1">Ops Simplified</h2>
              <p className="text-black/40 text-sm">Articles on clean infrastructure</p>
            </div>
            <Link to="/dashboard" className="text-sm text-black/30 hover:text-black flex items-center gap-1 transition-colors duration-150">
              All articles <ChevronRight size={14} />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-6 h-6 border border-black/20 border-t-black rounded-full"
              />
            </div>
          ) : articles.length === 0 ? (
            <div className="text-center py-20 border border-[#EDEDED] rounded-lg">
              <Minus size={32} className="mx-auto mb-4 text-black/10" />
              <p className="text-black/40">No articles yet</p>
            </div>
          ) : (
            <div>
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Tools Section */}
      <section className="py-16 border-t border-[#EDEDED]">
        <div className="max-w-4xl mx-auto px-6">
          <motion.p
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            viewport={{ once: true }}
            className="text-xs uppercase tracking-wider text-black/20 mb-6 text-center"
          >
            Tools & Frameworks
          </motion.p>
          <div className="flex flex-wrap justify-center gap-2">
            {['Docker', 'Terraform', 'Kubernetes', 'GitHub Actions', 'AWS', 'Vercel', 'Railway', 'Fly.io'].map((tool, i) => (
              <ToolLogo key={tool} name={tool} delay={i * 0.05} />
            ))}
          </div>
        </div>
      </section>

      {/* Manifesto Section */}
      <section id="manifesto" className="py-24 border-t border-[#EDEDED]">
        <div className="max-w-2xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center"
          >
            <h2 className="text-2xl font-medium text-black mb-8">The 2025 Ops Manifesto</h2>
            <div className="space-y-6 text-left">
              {[
                "Simplicity over complexity. Every added tool is a liability.",
                "Automate ruthlessly. Manual work doesn't scale.",
                "Ship first, optimize later. Perfect infra is the enemy of progress.",
                "Observability is non-negotiable. You can't fix what you can't see.",
                "Less ops, more product. Your job is to ship features, not babysit servers."
              ].map((line, i) => (
                <motion.p
                  key={i}
                  initial={{ opacity: 0, x: -10 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: i * 0.1 }}
                  className="text-black/60 leading-relaxed pl-6 border-l-2 border-[#EDEDED] hover:border-[#4A5CFF] hover:text-black transition-all duration-150"
                >
                  {line}
                </motion.p>
              ))}
            </div>
          </motion.div>
        </div>
      </section>

      {/* Footer - Single Line */}
      <footer className="py-8 border-t border-[#EDEDED]">
        <div className="max-w-4xl mx-auto px-6 text-center">
          <p className="text-xs text-black/30">
            © SimpleLessOps — Clean Infrastructure Insights
          </p>
        </div>
      </footer>
    </div>
  )
}
