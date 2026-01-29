import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Cpu, Zap, Code2,
  Terminal, Sparkles, ChevronRight, ExternalLink
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// AutoPyLab Design System
const theme = {
  primary: '#247CFF',
  dark: '#0A0F1F',
  gray: '#E8ECF3',
  white: '#FFFFFF',
}

// Animated Grid Background
function GridBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      {/* Animated grid */}
      <div
        className="absolute inset-0 opacity-[0.03]"
        style={{
          backgroundImage: `
            linear-gradient(${theme.primary}20 1px, transparent 1px),
            linear-gradient(90deg, ${theme.primary}20 1px, transparent 1px)
          `,
          backgroundSize: '60px 60px',
        }}
      />
      {/* Floating glow orbs */}
      <motion.div
        animate={{
          x: [0, 30, 0],
          y: [0, -20, 0],
          scale: [1, 1.1, 1]
        }}
        transition={{ duration: 15, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/4 left-1/4 w-96 h-96 rounded-full"
        style={{
          background: `radial-gradient(circle, ${theme.primary}15 0%, transparent 70%)`,
          filter: 'blur(40px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, -20, 0],
          y: [0, 30, 0],
          scale: [1, 1.15, 1]
        }}
        transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-1/3 right-1/4 w-80 h-80 rounded-full"
        style={{
          background: `radial-gradient(circle, ${theme.primary}10 0%, transparent 70%)`,
          filter: 'blur(60px)'
        }}
      />
    </div>
  )
}

// Neural Network Illustration
function NeuralIllustration() {
  return (
    <motion.svg
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1.5, delay: 0.5 }}
      viewBox="0 0 400 300"
      className="w-full max-w-md mx-auto"
    >
      {/* Nodes */}
      {[
        { cx: 60, cy: 80 }, { cx: 60, cy: 150 }, { cx: 60, cy: 220 },
        { cx: 200, cy: 60 }, { cx: 200, cy: 130 }, { cx: 200, cy: 200 }, { cx: 200, cy: 270 },
        { cx: 340, cy: 110 }, { cx: 340, cy: 190 }
      ].map((node, i) => (
        <motion.circle
          key={i}
          cx={node.cx}
          cy={node.cy}
          r="8"
          fill="none"
          stroke={theme.primary}
          strokeWidth="1.5"
          initial={{ scale: 0, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: i * 0.1, duration: 0.5 }}
        />
      ))}
      {/* Connections */}
      {[
        "M68 80 L192 60", "M68 80 L192 130", "M68 150 L192 130", "M68 150 L192 200",
        "M68 220 L192 200", "M68 220 L192 270", "M208 60 L332 110", "M208 130 L332 110",
        "M208 130 L332 190", "M208 200 L332 190", "M208 270 L332 190"
      ].map((d, i) => (
        <motion.path
          key={i}
          d={d}
          stroke={theme.primary}
          strokeWidth="1"
          strokeOpacity="0.3"
          fill="none"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ delay: 0.8 + i * 0.05, duration: 0.8 }}
        />
      ))}
      {/* Glow effect on center nodes */}
      <motion.circle
        cx="200"
        cy="130"
        r="20"
        fill={`${theme.primary}20`}
        animate={{ scale: [1, 1.5, 1], opacity: [0.5, 0.2, 0.5] }}
        transition={{ duration: 3, repeat: Infinity }}
      />
    </motion.svg>
  )
}

// Glass Card Component
function GlassCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.6, delay, ease: EASE_OUT }}
      className={`bg-white/70 backdrop-blur-xl border border-white/50 rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.04)] ${className}`}
    >
      {children}
    </motion.div>
  )
}

// Article Card
function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: EASE_OUT }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -8, transition: { duration: 0.3 } }}
          className="group bg-white rounded-2xl border border-gray-100 overflow-hidden shadow-[0_4px_20px_rgba(0,0,0,0.03)] hover:shadow-[0_20px_40px_rgba(36,124,255,0.1)] transition-all duration-500"
        >
          {/* Colored top bar */}
          <div className="h-1 bg-gradient-to-r from-[#247CFF] to-[#247CFF]/50" />

          <div className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <span className="px-3 py-1 text-xs font-medium rounded-full bg-[#247CFF]/10 text-[#247CFF]">
                Python
              </span>
              <span className="px-3 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-500">
                Automation
              </span>
            </div>

            <h3 className="text-xl font-semibold text-[#0A0F1F] mb-3 line-clamp-2 group-hover:text-[#247CFF] transition-colors">
              {article.title}
            </h3>

            <p className="text-gray-500 text-sm leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Discover innovative automation techniques...'}
            </p>

            <div className="flex items-center justify-between pt-4 border-t border-gray-100">
              <div className="flex items-center gap-3 text-xs text-gray-400">
                <span className="flex items-center gap-1">
                  <Calendar size={12} />
                  {new Date(article.published_at || article.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                </span>
                {article.reading_time && (
                  <span className="flex items-center gap-1">
                    <Clock size={12} />
                    {article.reading_time} min
                  </span>
                )}
              </div>
              <ArrowRight size={16} className="text-gray-300 group-hover:text-[#247CFF] group-hover:translate-x-1 transition-all" />
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Lab Tool Card
function LabToolCard({ icon: Icon, title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -4 }}
      className="text-center p-8"
    >
      <div className="w-14 h-14 mx-auto mb-4 rounded-2xl bg-[#247CFF]/5 flex items-center justify-center">
        <Icon size={24} className="text-[#247CFF]" strokeWidth={1.5} />
      </div>
      <h3 className="text-lg font-semibold text-[#0A0F1F] mb-2">{title}</h3>
      <p className="text-sm text-gray-500 leading-relaxed">{description}</p>
    </motion.div>
  )
}

export default function AutoPyLab() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const heroRef = useRef(null)
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] })
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 150])
  const heroOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  useEffect(() => {
    loadArticles()
  }, [])

  const loadArticles = async () => {
    try {
      const res = await blogApi.getArticles('autopylab.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-white" style={{ fontFamily: "'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden" style={{ background: theme.dark }}>
        <GridBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full mb-12"
            style={{
              background: 'rgba(36, 124, 255, 0.1)',
              border: '1px solid rgba(36, 124, 255, 0.2)'
            }}
          >
            <Sparkles size={14} className="text-[#247CFF]" />
            <span className="text-sm text-[#247CFF] font-medium">AI-Powered Automation Lab</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="text-5xl md:text-7xl lg:text-8xl font-extrabold text-white mb-6 tracking-tight leading-[0.95]"
          >
            Automate Everything.
            <span className="block text-[#247CFF]">Beautifully.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            className="text-xl text-white/50 max-w-xl mx-auto mb-10"
          >
            Python automation, AI scripts, and intelligent workflows for the modern developer.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.6 }}
          >
            <motion.a
              href="#experiments"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-2xl text-white font-semibold"
              style={{
                background: theme.primary,
                boxShadow: '0 20px 40px -10px rgba(36, 124, 255, 0.4)'
              }}
            >
              Explore Experiments
              <ArrowRight size={18} />
            </motion.a>
          </motion.div>

          {/* Neural Illustration */}
          <div className="mt-16">
            <NeuralIllustration />
          </div>
        </motion.div>

        {/* Scroll indicator */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.5 }}
          className="absolute bottom-8 left-1/2 -translate-x-1/2"
        >
          <motion.div
            animate={{ y: [0, 8, 0] }}
            transition={{ duration: 2, repeat: Infinity }}
            className="w-6 h-10 rounded-full border border-white/20 flex items-start justify-center p-2"
          >
            <div className="w-1 h-2 rounded-full bg-white/30" />
          </motion.div>
        </motion.div>
      </section>

      {/* Lab Tools Section */}
      <section className="py-24 bg-[#F8FAFC]">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2 className="text-3xl font-bold text-[#0A0F1F] mb-4">Lab Tools</h2>
            <p className="text-gray-500">Powerful tools for intelligent automation</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <LabToolCard
              icon={Terminal}
              title="Script Engine"
              description="Execute Python scripts with real-time monitoring and intelligent error handling."
              delay={0.1}
            />
            <LabToolCard
              icon={Cpu}
              title="AI Pipeline"
              description="Build and deploy machine learning pipelines with minimal configuration."
              delay={0.2}
            />
            <LabToolCard
              icon={Zap}
              title="Auto Tasks"
              description="Schedule and automate repetitive tasks with smart triggers."
              delay={0.3}
            />
          </div>
        </div>
      </section>

      {/* Latest Experiments */}
      <section id="experiments" className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-bold text-[#0A0F1F] mb-2">Latest Experiments</h2>
              <p className="text-gray-500">Fresh automation insights and techniques</p>
            </div>
            <Link to="/dashboard" className="text-[#247CFF] text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all">
              View all <ChevronRight size={16} />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-8 h-8 border-2 border-[#247CFF] border-t-transparent rounded-full"
              />
            </div>
          ) : articles.length === 0 ? (
            <GlassCard className="p-16 text-center">
              <Code2 size={48} className="mx-auto mb-4 text-gray-300" strokeWidth={1} />
              <h3 className="text-xl font-semibold text-[#0A0F1F] mb-2">No experiments yet</h3>
              <p className="text-gray-500">New automation content coming soon...</p>
            </GlassCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12" style={{ background: theme.dark }}>
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-[#247CFF] flex items-center justify-center">
                <Zap size={16} className="text-white" />
              </div>
              <span className="font-semibold text-white">AutoPyLab</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-white/40">
              <Link to="/dashboard" className="hover:text-white transition-colors">Dashboard</Link>
              <a href="https://github.com" target="_blank" rel="noopener noreferrer" className="hover:text-white transition-colors">GitHub</a>
              <a href="#" className="hover:text-white transition-colors">RSS</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-white/10 text-center">
            <p className="text-xs text-white/30">Powered by Blogs Zombies v2 — AI Content Generation</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
