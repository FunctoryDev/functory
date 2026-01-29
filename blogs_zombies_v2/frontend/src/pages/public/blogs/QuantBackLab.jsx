import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, TrendingUp, BarChart2,
  Activity, Target, ChevronRight, LineChart, PieChart
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// QuantBackLab Design System - Premium Finance 2025
const theme = {
  petroleum: '#0E1F2F',
  turquoise: '#1EC9D6',
  gray: '#E5E9EF',
  gold: '#D4A757',
  white: '#FFFFFF',
}

// Animated Chart Background
function ChartBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      {/* Grid pattern */}
      <div
        className="absolute inset-0 opacity-[0.03]"
        style={{
          backgroundImage: `
            linear-gradient(${theme.turquoise}30 1px, transparent 1px),
            linear-gradient(90deg, ${theme.turquoise}30 1px, transparent 1px)
          `,
          backgroundSize: '40px 40px',
        }}
      />
      {/* Animated curve */}
      <motion.svg
        className="absolute inset-0 w-full h-full"
        viewBox="0 0 1200 600"
        preserveAspectRatio="none"
      >
        <motion.path
          d="M0,400 Q150,350 300,380 T600,300 T900,350 T1200,280"
          fill="none"
          stroke={theme.turquoise}
          strokeWidth="1"
          strokeOpacity="0.2"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 3, ease: "easeOut" }}
        />
        <motion.path
          d="M0,450 Q200,400 400,420 T800,350 T1200,320"
          fill="none"
          stroke={theme.gold}
          strokeWidth="1"
          strokeOpacity="0.1"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 3, delay: 0.5, ease: "easeOut" }}
        />
      </motion.svg>
    </div>
  )
}

// Mini Dashboard Illustration
function DashboardIllustration() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8, delay: 0.5 }}
      className="flex items-center justify-center gap-4"
    >
      {[
        { label: 'Sharpe', value: '1.82', color: theme.turquoise },
        { label: 'Return', value: '+24.3%', color: theme.gold },
        { label: 'MaxDD', value: '-8.2%', color: theme.gray },
      ].map((metric, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.7 + i * 0.1, duration: 0.4 }}
          className="px-6 py-4 rounded-xl border"
          style={{
            background: 'rgba(255,255,255,0.03)',
            borderColor: 'rgba(255,255,255,0.08)'
          }}
        >
          <p className="text-xs uppercase tracking-wider text-white/40 mb-1">{metric.label}</p>
          <p className="text-2xl font-semibold" style={{ color: metric.color }}>{metric.value}</p>
        </motion.div>
      ))}
    </motion.div>
  )
}

// Premium Card Component
function PremiumCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`bg-white rounded-xl border border-[#E5E9EF] shadow-[0_4px_24px_rgba(0,0,0,0.04)] ${className}`}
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
      transition={{ duration: 0.5, delay: index * 0.08, ease: EASE_OUT }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -4, transition: { duration: 0.2 } }}
          className="group bg-white rounded-xl border border-[#E5E9EF] overflow-hidden hover:border-[#1EC9D6]/30 hover:shadow-[0_12px_40px_rgba(30,201,214,0.08)] transition-all duration-300"
        >
          {/* Turquoise accent line */}
          <div className="h-0.5 bg-gradient-to-r from-[#1EC9D6] to-[#D4A757]" />

          <div className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <span className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded-md bg-[#1EC9D6]/10 text-[#1EC9D6]">
                Quant
              </span>
              <span className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded-md bg-[#0E1F2F]/5 text-[#0E1F2F]/50">
                Strategy
              </span>
            </div>

            <h3 className="text-lg font-semibold text-[#0E1F2F] mb-3 line-clamp-2 group-hover:text-[#1EC9D6] transition-colors" style={{ fontFamily: "'IBM Plex Sans', sans-serif" }}>
              {article.title}
            </h3>

            <p className="text-[#0E1F2F]/50 text-sm leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Explore quantitative trading strategies...'}
            </p>

            <div className="flex items-center justify-between pt-4 border-t border-[#E5E9EF]">
              <div className="flex items-center gap-4 text-xs text-[#0E1F2F]/40">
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
              <ArrowRight size={14} className="text-[#0E1F2F]/20 group-hover:text-[#1EC9D6] group-hover:translate-x-1 transition-all" />
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Indicator Card
function IndicatorCard({ icon: Icon, title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      whileHover={{ y: -4 }}
      className="bg-white rounded-xl p-6 border border-[#E5E9EF] hover:border-[#1EC9D6]/30 transition-all cursor-pointer"
    >
      <div className="w-10 h-10 rounded-lg bg-[#0E1F2F]/5 flex items-center justify-center mb-4">
        <Icon size={20} className="text-[#1EC9D6]" strokeWidth={1.5} />
      </div>
      <h3 className="text-base font-semibold text-[#0E1F2F] mb-2" style={{ fontFamily: "'IBM Plex Sans', sans-serif" }}>{title}</h3>
      <p className="text-sm text-[#0E1F2F]/50 leading-relaxed">{description}</p>
    </motion.div>
  )
}

// Learning Card
function LearningCard({ title, description, level, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -6, scale: 1.01 }}
      className="bg-white rounded-xl p-8 border border-[#E5E9EF] hover:shadow-[0_20px_50px_rgba(30,201,214,0.1)] transition-all cursor-pointer"
    >
      <span className="inline-block px-3 py-1 text-xs font-medium rounded-full bg-[#D4A757]/10 text-[#D4A757] mb-4">
        {level}
      </span>
      <h3 className="text-xl font-semibold text-[#0E1F2F] mb-3" style={{ fontFamily: "'IBM Plex Sans', sans-serif" }}>{title}</h3>
      <p className="text-sm text-[#0E1F2F]/50 leading-relaxed">{description}</p>
    </motion.div>
  )
}

export default function QuantBackLab() {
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
      const res = await blogApi.getArticles('quantbacklab.com', { limit: 6 })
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
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden" style={{ background: theme.petroleum }}>
        <ChartBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg mb-8 border"
            style={{
              background: 'rgba(30, 201, 214, 0.1)',
              borderColor: 'rgba(30, 201, 214, 0.2)'
            }}
          >
            <TrendingUp size={14} className="text-[#1EC9D6]" />
            <span className="text-sm text-[#1EC9D6] font-medium">Quantitative Finance</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-4xl md:text-6xl lg:text-7xl font-semibold text-white mb-6 tracking-tight"
          >
            Quantitative finance
            <br />
            <span className="text-[#1EC9D6]">without the complexity.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg text-white/40 max-w-lg mx-auto mb-10"
          >
            Backtesting, indicators, and algorithmic strategies for modern traders.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <motion.a
              href="#backtests"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-lg text-[#0E1F2F] font-semibold"
              style={{
                background: theme.turquoise,
                boxShadow: '0 15px 40px -10px rgba(30, 201, 214, 0.4)'
              }}
            >
              Explore Strategies
              <ArrowRight size={18} />
            </motion.a>
          </motion.div>

          {/* Mini Dashboard */}
          <div className="mt-16">
            <DashboardIllustration />
          </div>
        </motion.div>
      </section>

      {/* Backtests Explained */}
      <section id="backtests" className="py-24 bg-[#F8F9FA]">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#0E1F2F] mb-3">Backtests Explained</h2>
            <p className="text-[#0E1F2F]/50">Understand the fundamentals of quantitative trading</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <IndicatorCard
              icon={LineChart}
              title="Technical Indicators"
              description="Moving averages, RSI, MACD and modern quantitative signals."
              delay={0.1}
            />
            <IndicatorCard
              icon={Activity}
              title="Performance Curves"
              description="Equity curves, drawdown analysis, and risk metrics."
              delay={0.15}
            />
            <IndicatorCard
              icon={PieChart}
              title="Statistical Models"
              description="Mean reversion, momentum, and factor-based strategies."
              delay={0.2}
            />
          </div>
        </div>
      </section>

      {/* Indicators & Strategies */}
      <section className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-semibold text-[#0E1F2F] mb-2">Indicators & Strategies</h2>
              <p className="text-[#0E1F2F]/50">Latest quantitative insights</p>
            </div>
            <Link to="/dashboard" className="text-[#1EC9D6] text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all">
              View all <ChevronRight size={16} />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-8 h-8 border-2 border-[#1EC9D6] border-t-transparent rounded-full"
              />
            </div>
          ) : articles.length === 0 ? (
            <PremiumCard className="p-16 text-center">
              <BarChart2 size={48} className="mx-auto mb-4 text-[#0E1F2F]/20" strokeWidth={1} />
              <h3 className="text-xl font-semibold text-[#0E1F2F] mb-2">No strategies yet</h3>
              <p className="text-[#0E1F2F]/50">Quantitative content coming soon...</p>
            </PremiumCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Learn Quant */}
      <section className="py-24 bg-[#F8F9FA]">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#0E1F2F] mb-3">Learn Quant Smoothly</h2>
            <p className="text-[#0E1F2F]/50">From basics to advanced portfolio optimization</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <LearningCard
              title="Backtesting Basics"
              description="Learn to validate trading strategies with historical data."
              level="Beginner"
              delay={0.1}
            />
            <LearningCard
              title="Statistical Edges"
              description="Discover how to find and exploit market inefficiencies."
              level="Intermediate"
              delay={0.15}
            />
            <LearningCard
              title="Portfolio Optimization"
              description="Modern portfolio theory and risk-adjusted returns."
              level="Advanced"
              delay={0.2}
            />
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12" style={{ background: theme.petroleum }}>
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-[#1EC9D6] flex items-center justify-center">
                <TrendingUp size={16} className="text-[#0E1F2F]" />
              </div>
              <span className="font-semibold text-white">QuantBackLab</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-white/30">
              <Link to="/dashboard" className="hover:text-[#1EC9D6] transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-[#1EC9D6] transition-colors">GitHub</a>
              <a href="#" className="hover:text-[#1EC9D6] transition-colors">Discord</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-white/10 text-center">
            <p className="text-xs text-white/20">Powered by Blogs Zombies v2 — AI Content Generation</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
