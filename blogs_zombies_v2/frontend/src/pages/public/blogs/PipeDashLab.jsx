import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Database, BarChart3,
  GitMerge, Activity, Layers, ChevronRight, ArrowUpRight
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// PipeDashLab Design System - Analytical & Structured
const theme = {
  green: '#00C47A',
  slate: '#1E2A38',
  gray: '#DDE1E6',
  white: '#FFFFFF',
}

// Pipeline Diagram Background
function PipelineBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden opacity-10">
      {/* Horizontal lines */}
      {[...Array(8)].map((_, i) => (
        <motion.div
          key={`h-${i}`}
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: 1.5, delay: i * 0.1, ease: EASE_OUT }}
          className="absolute h-[1px] bg-gradient-to-r from-transparent via-[#00C47A] to-transparent"
          style={{
            top: `${12 + i * 12}%`,
            left: '10%',
            right: '10%',
            transformOrigin: 'left'
          }}
        />
      ))}
      {/* Vertical connectors */}
      {[...Array(5)].map((_, i) => (
        <motion.div
          key={`v-${i}`}
          initial={{ scaleY: 0 }}
          animate={{ scaleY: 1 }}
          transition={{ duration: 1, delay: 0.5 + i * 0.15, ease: EASE_OUT }}
          className="absolute w-[1px] bg-gradient-to-b from-[#00C47A] to-transparent"
          style={{
            left: `${20 + i * 15}%`,
            top: '20%',
            height: '60%',
            transformOrigin: 'top'
          }}
        />
      ))}
      {/* Data nodes */}
      {[
        { x: 20, y: 25 }, { x: 35, y: 40 }, { x: 50, y: 30 },
        { x: 65, y: 50 }, { x: 80, y: 35 }, { x: 35, y: 70 },
        { x: 65, y: 75 }, { x: 50, y: 60 }
      ].map((pos, i) => (
        <motion.div
          key={`node-${i}`}
          initial={{ scale: 0, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ duration: 0.4, delay: 1 + i * 0.1 }}
          className="absolute w-2 h-2 rounded-full bg-[#00C47A]"
          style={{ left: `${pos.x}%`, top: `${pos.y}%` }}
        />
      ))}
    </div>
  )
}

// Minimal Pipeline Illustration
function PipelineIllustration() {
  const stages = [
    { label: 'Extract', icon: Database },
    { label: 'Transform', icon: GitMerge },
    { label: 'Load', icon: Layers },
    { label: 'Monitor', icon: Activity },
  ]

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1 }}
      className="flex items-center justify-center gap-4 md:gap-8"
    >
      {stages.map((stage, i) => (
        <div key={i} className="flex items-center">
          <motion.div
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ delay: i * 0.15, duration: 0.4 }}
            className="flex flex-col items-center"
          >
            <div className="w-12 h-12 md:w-16 md:h-16 rounded-2xl border border-[#00C47A]/30 bg-[#1E2A38] flex items-center justify-center mb-2">
              <stage.icon size={24} className="text-[#00C47A]" strokeWidth={1.5} />
            </div>
            <span className="text-xs text-white/40 font-medium">{stage.label}</span>
          </motion.div>
          {i < stages.length - 1 && (
            <motion.div
              initial={{ scaleX: 0 }}
              animate={{ scaleX: 1 }}
              transition={{ delay: 0.3 + i * 0.15, duration: 0.4 }}
              className="w-8 md:w-16 h-[1px] bg-gradient-to-r from-[#00C47A]/50 to-[#00C47A]/20 mx-2 md:mx-4"
              style={{ transformOrigin: 'left' }}
            />
          )}
        </div>
      ))}
    </motion.div>
  )
}

// Structured Card Component
function StructuredCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`bg-white rounded-2xl border border-[#DDE1E6] shadow-[0_4px_24px_rgba(0,0,0,0.04)] ${className}`}
    >
      {children}
    </motion.div>
  )
}

// Article Card with analytical design
function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.08, ease: EASE_OUT }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -4, transition: { duration: 0.2 } }}
          className="group bg-white rounded-2xl border border-[#DDE1E6] overflow-hidden hover:border-[#00C47A]/30 hover:shadow-[0_8px_32px_rgba(0,196,122,0.08)] transition-all duration-300"
        >
          <div className="p-6">
            {/* Tags */}
            <div className="flex items-center gap-2 mb-4">
              <span className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded-md bg-[#00C47A]/10 text-[#00C47A] border border-[#00C47A]/20">
                Pipeline
              </span>
              <span className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded-md bg-[#1E2A38]/5 text-[#1E2A38]/60 border border-[#1E2A38]/10">
                ETL
              </span>
            </div>

            {/* Title */}
            <h3 className="text-lg font-semibold text-[#1E2A38] mb-3 line-clamp-2 group-hover:text-[#00C47A] transition-colors">
              {article.title}
            </h3>

            {/* Description */}
            <p className="text-sm text-[#1E2A38]/50 leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Learn about modern data pipeline architectures...'}
            </p>

            {/* Footer */}
            <div className="flex items-center justify-between pt-4 border-t border-[#DDE1E6]">
              <div className="flex items-center gap-4 text-xs text-[#1E2A38]/40">
                <span className="flex items-center gap-1.5">
                  <Calendar size={12} />
                  {new Date(article.published_at || article.created_at).toLocaleDateString('en-US', {
                    month: 'short',
                    day: 'numeric',
                    year: '2-digit'
                  })}
                </span>
                {article.reading_time && (
                  <span className="flex items-center gap-1.5">
                    <Clock size={12} />
                    {article.reading_time}m
                  </span>
                )}
              </div>
              <div className="w-7 h-7 rounded-lg border border-[#DDE1E6] flex items-center justify-center group-hover:bg-[#00C47A] group-hover:border-[#00C47A] transition-all">
                <ArrowUpRight size={14} className="text-[#1E2A38]/30 group-hover:text-white transition-colors" />
              </div>
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Dashboard Preview Card
function DashboardCard({ title, value, change, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      whileInView={{ opacity: 1, scale: 1 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="bg-white rounded-xl border border-[#DDE1E6] p-4"
    >
      <div className="flex items-start justify-between mb-2">
        <span className="text-xs text-[#1E2A38]/40 font-medium uppercase tracking-wider">{title}</span>
        <BarChart3 size={14} className="text-[#00C47A]" />
      </div>
      <div className="text-2xl font-bold text-[#1E2A38] mb-1">{value}</div>
      <div className={`text-xs font-medium ${change >= 0 ? 'text-[#00C47A]' : 'text-red-500'}`}>
        {change >= 0 ? '+' : ''}{change}% from last week
      </div>
    </motion.div>
  )
}

// Tool/Framework Logo
function ToolLogo({ name, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      whileInView={{ opacity: 1 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="flex items-center justify-center h-12 px-6 rounded-lg bg-[#1E2A38]/5 border border-[#1E2A38]/10"
    >
      <span className="text-sm font-semibold text-[#1E2A38]/40 tracking-wide">{name}</span>
    </motion.div>
  )
}

export default function PipeDashLab() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const heroRef = useRef(null)
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] })
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 100])
  const heroOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  useEffect(() => {
    loadArticles()
  }, [])

  const loadArticles = async () => {
    try {
      const res = await blogApi.getArticles('pipedashlab.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-white" style={{ fontFamily: "'IBM Plex Sans', 'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden" style={{ background: theme.slate }}>
        <PipelineBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg mb-8 border border-[#00C47A]/20 bg-[#00C47A]/5"
          >
            <Activity size={14} className="text-[#00C47A]" />
            <span className="text-sm text-[#00C47A] font-medium">Data Engineering Hub</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-5xl md:text-6xl lg:text-7xl font-semibold text-white mb-6 tracking-tight"
          >
            Data Pipelines,
            <br />
            <span className="text-[#00C47A]">Reimagined.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg text-white/40 max-w-lg mx-auto mb-12"
          >
            Modern ETL patterns, observability dashboards, and data engineering best practices.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <motion.a
              href="#pipelines"
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-xl text-[#1E2A38] font-semibold bg-white border-2 border-[#00C47A] hover:bg-[#00C47A] hover:text-white transition-all duration-300"
            >
              Explore Pipelines
              <ArrowRight size={18} />
            </motion.a>
          </motion.div>

          {/* Pipeline Illustration */}
          <div className="mt-20">
            <PipelineIllustration />
          </div>
        </motion.div>
      </section>

      {/* Dashboards & Observability */}
      <section className="py-24 bg-[#F8F9FA]">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#1E2A38] mb-3">Dashboards & Observability</h2>
            <p className="text-[#1E2A38]/50">Real-time metrics for your data infrastructure</p>
          </motion.div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <DashboardCard title="Pipelines" value="47" change={12} delay={0.1} />
            <DashboardCard title="Records/s" value="2.4M" change={8} delay={0.15} />
            <DashboardCard title="Uptime" value="99.9%" change={0.1} delay={0.2} />
            <DashboardCard title="Latency" value="45ms" change={-15} delay={0.25} />
          </div>
        </div>
      </section>

      {/* Trending Pipelines */}
      <section id="pipelines" className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-semibold text-[#1E2A38] mb-2">Trending Pipelines</h2>
              <p className="text-[#1E2A38]/50">Latest data engineering patterns and tutorials</p>
            </div>
            <Link to="/dashboard" className="text-[#00C47A] text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all">
              View all <ChevronRight size={16} />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-8 h-8 border-2 border-[#00C47A] border-t-transparent rounded-full"
              />
            </div>
          ) : articles.length === 0 ? (
            <StructuredCard className="p-16 text-center">
              <Database size={48} className="mx-auto mb-4 text-[#DDE1E6]" strokeWidth={1} />
              <h3 className="text-xl font-semibold text-[#1E2A38] mb-2">No pipelines yet</h3>
              <p className="text-[#1E2A38]/50">Data engineering content coming soon...</p>
            </StructuredCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Tools & Frameworks */}
      <section className="py-24 bg-[#F8F9FA]">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#1E2A38] mb-3">Tools & Frameworks</h2>
            <p className="text-[#1E2A38]/50">Technologies we cover</p>
          </motion.div>

          <div className="flex flex-wrap justify-center gap-4">
            {['Apache Airflow', 'dbt', 'Snowflake', 'Databricks', 'Apache Kafka', 'Spark', 'Fivetran', 'Dagster'].map((tool, i) => (
              <ToolLogo key={tool} name={tool} delay={i * 0.05} />
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12" style={{ background: '#151B23' }}>
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-[#00C47A] flex items-center justify-center">
                <Database size={16} className="text-white" />
              </div>
              <span className="font-semibold text-white">PipeDashLab</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-white/30">
              <Link to="/dashboard" className="hover:text-white transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-white transition-colors">GitHub</a>
              <a href="#" className="hover:text-white transition-colors">Docs</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-white/5 text-center">
            <p className="text-xs text-white/20">Powered by Blogs Zombies v2 — AI Content Generation</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
