import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Rocket, Zap, Layers,
  Code, Sparkles, ChevronRight, Box, Cpu, Users
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// WeekendSaaSLab Design System - Pastel Maker Culture
const theme = {
  sky: '#85C7F2',
  peach: '#FFEEE2',
  gray: '#F7F7F7',
  dark: '#111111',
}

// Pastel Background with soft shapes
function PastelBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      {/* Soft gradient base */}
      <div className="absolute inset-0 bg-gradient-to-br from-[#FFEEE2] via-white to-[#E8F4FD]" />

      {/* Floating soft shapes */}
      <motion.div
        animate={{
          x: [0, 20, 0],
          y: [0, -15, 0],
          scale: [1, 1.05, 1]
        }}
        transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-20 left-[10%] w-72 h-72 rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(133, 199, 242, 0.3) 0%, transparent 70%)',
          filter: 'blur(40px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, -15, 0],
          y: [0, 20, 0],
          scale: [1, 1.08, 1]
        }}
        transition={{ duration: 15, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-20 right-[15%] w-96 h-96 rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(255, 238, 226, 0.6) 0%, transparent 70%)',
          filter: 'blur(50px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, 10, 0],
          y: [0, 10, 0],
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-64 h-64 rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(133, 199, 242, 0.15) 0%, transparent 70%)',
          filter: 'blur(30px)'
        }}
      />
    </div>
  )
}

// SaaS Stack Illustration
function SaaSStackIllustration() {
  const cards = [
    { y: 0, rotate: -3, color: '#85C7F2', label: 'Landing' },
    { y: -15, rotate: 0, color: '#FFEEE2', label: 'Dashboard' },
    { y: -30, rotate: 3, color: '#E8F4FD', label: 'API' },
  ]

  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8, delay: 0.5 }}
      className="relative w-64 h-48 mx-auto"
    >
      {cards.map((card, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 50, rotate: 0 }}
          animate={{ opacity: 1, y: card.y, rotate: card.rotate }}
          transition={{ delay: 0.7 + i * 0.15, duration: 0.5 }}
          whileHover={{ y: card.y - 10, rotate: 0, transition: { duration: 0.2 } }}
          className="absolute inset-x-4 h-32 rounded-2xl shadow-lg cursor-pointer"
          style={{
            background: card.color,
            border: '2px solid rgba(255,255,255,0.8)',
            zIndex: i
          }}
        >
          <div className="p-4">
            <div className="w-8 h-1 rounded-full bg-black/10 mb-2" />
            <div className="w-16 h-1 rounded-full bg-black/5" />
            <span className="absolute bottom-3 right-4 text-xs font-medium text-black/30">{card.label}</span>
          </div>
        </motion.div>
      ))}
    </motion.div>
  )
}

// Soft Card Component
function SoftCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`bg-white rounded-[20px] shadow-[0_4px_24px_rgba(0,0,0,0.04)] border border-black/5 ${className}`}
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
          whileHover={{ y: -6, transition: { duration: 0.2 } }}
          className="group bg-white rounded-[20px] border border-black/5 overflow-hidden shadow-[0_4px_20px_rgba(0,0,0,0.03)] hover:shadow-[0_16px_40px_rgba(133,199,242,0.15)] transition-all duration-300"
        >
          {/* Gradient top accent */}
          <div className="h-1.5 bg-gradient-to-r from-[#85C7F2] via-[#FFEEE2] to-[#85C7F2]" />

          <div className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <span className="px-3 py-1 text-xs font-medium rounded-full bg-[#85C7F2]/15 text-[#111]">
                Weekend Build
              </span>
              <span className="px-3 py-1 text-xs font-medium rounded-full bg-[#FFEEE2] text-[#111]/60">
                SaaS
              </span>
            </div>

            <h3 className="text-lg font-bold text-[#111] mb-3 line-clamp-2 group-hover:text-[#85C7F2] transition-colors" style={{ fontFamily: "'Manrope', sans-serif" }}>
              {article.title}
            </h3>

            <p className="text-[#111]/50 text-sm leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Build your next SaaS product...'}
            </p>

            <div className="flex items-center justify-between pt-4 border-t border-black/5">
              <div className="flex items-center gap-3 text-xs text-[#111]/40">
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
              <div className="w-8 h-8 rounded-full bg-[#85C7F2]/10 flex items-center justify-center group-hover:bg-[#85C7F2] transition-colors">
                <ArrowRight size={14} className="text-[#111]/30 group-hover:text-white transition-colors" />
              </div>
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Template Card
function TemplateCard({ icon: Icon, title, description, gradient, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -4, scale: 1.02 }}
      className="bg-white rounded-[20px] p-6 border border-black/5 shadow-[0_4px_20px_rgba(0,0,0,0.03)] cursor-pointer"
    >
      <div
        className="w-12 h-12 rounded-2xl flex items-center justify-center mb-4"
        style={{ background: gradient }}
      >
        <Icon size={22} className="text-[#111]" strokeWidth={1.5} />
      </div>
      <h3 className="text-lg font-bold text-[#111] mb-2" style={{ fontFamily: "'Manrope', sans-serif" }}>{title}</h3>
      <p className="text-sm text-[#111]/50 leading-relaxed">{description}</p>
    </motion.div>
  )
}

// Creator Story Card
function CreatorCard({ name, role, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      whileInView={{ opacity: 1, scale: 1 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="flex items-center gap-4 p-4 bg-white/50 rounded-2xl"
    >
      <div className="w-12 h-12 rounded-full bg-gradient-to-br from-[#85C7F2] to-[#FFEEE2]" />
      <div>
        <p className="font-semibold text-[#111]" style={{ fontFamily: "'Manrope', sans-serif" }}>{name}</p>
        <p className="text-sm text-[#111]/40">{role}</p>
      </div>
    </motion.div>
  )
}

export default function WeekendSaaSLab() {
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
      const res = await blogApi.getArticles('weekendsaaslab.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-white" style={{ fontFamily: "'Manrope', 'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden">
        <PastelBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full mb-8 bg-white shadow-sm border border-black/5"
          >
            <Rocket size={14} className="text-[#85C7F2]" />
            <span className="text-sm text-[#111] font-medium">48h to Launch</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-5xl md:text-6xl lg:text-7xl font-bold text-[#111] mb-6 tracking-tight"
          >
            Build SaaS Products
            <br />
            <span className="text-[#85C7F2]">on Weekends.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg text-[#111]/50 max-w-md mx-auto mb-10"
          >
            Templates, guides, and maker stories for rapid MVP development.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <motion.a
              href="#projects"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-full text-white font-semibold"
              style={{
                background: '#111',
                boxShadow: '0 10px 30px -10px rgba(0,0,0,0.3)'
              }}
            >
              Start Building
              <ArrowRight size={18} />
            </motion.a>
          </motion.div>

          {/* SaaS Stack Illustration */}
          <div className="mt-16">
            <SaaSStackIllustration />
          </div>
        </motion.div>
      </section>

      {/* SaaS Templates Section */}
      <section className="py-24 bg-[#F7F7F7]">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#111] mb-3">SaaS Templates</h2>
            <p className="text-[#111]/50">Ready-to-build patterns for your next product</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <TemplateCard
              icon={Code}
              title="API-first SaaS"
              description="Build scalable APIs with authentication, rate limiting, and usage tracking."
              gradient="linear-gradient(135deg, #85C7F2 0%, #E8F4FD 100%)"
              delay={0.1}
            />
            <TemplateCard
              icon={Zap}
              title="Automation SaaS"
              description="Create workflow automation tools with triggers, actions, and integrations."
              gradient="linear-gradient(135deg, #FFEEE2 0%, #FFF5EE 100%)"
              delay={0.2}
            />
            <TemplateCard
              icon={Cpu}
              title="AI-powered MVPs"
              description="Launch AI products with LLM integration, prompts, and smart features."
              gradient="linear-gradient(135deg, #E8F4FD 0%, #85C7F2 100%)"
              delay={0.3}
            />
          </div>
        </div>
      </section>

      {/* Weekend Projects */}
      <section id="projects" className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-bold text-[#111] mb-2">Weekend Projects</h2>
              <p className="text-[#111]/50">Step-by-step guides to ship fast</p>
            </div>
            <Link to="/dashboard" className="text-[#85C7F2] text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all">
              View all <ChevronRight size={16} />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-8 h-8 border-2 border-[#85C7F2] border-t-transparent rounded-full"
              />
            </div>
          ) : articles.length === 0 ? (
            <SoftCard className="p-16 text-center">
              <Box size={48} className="mx-auto mb-4 text-[#111]/20" strokeWidth={1} />
              <h3 className="text-xl font-bold text-[#111] mb-2">No projects yet</h3>
              <p className="text-[#111]/50">Weekend builds coming soon...</p>
            </SoftCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Creator Stories */}
      <section className="py-24 bg-gradient-to-b from-white to-[#FFEEE2]/30">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#111] mb-3">Creator Stories</h2>
            <p className="text-[#111]/50">Learn from indie makers</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <CreatorCard name="Alex Chen" role="Built 3 SaaS in 6 months" delay={0.1} />
            <CreatorCard name="Sarah Kim" role="$10k MRR solo founder" delay={0.15} />
            <CreatorCard name="Mike Peters" role="Full-stack indie hacker" delay={0.2} />
            <CreatorCard name="Emma Wilson" role="No-code maker" delay={0.25} />
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 bg-white border-t border-black/5">
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#85C7F2] to-[#FFEEE2] flex items-center justify-center">
                <Rocket size={16} className="text-[#111]" />
              </div>
              <span className="font-bold text-[#111]">WeekendSaaSLab</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-[#111]/40">
              <Link to="/dashboard" className="hover:text-[#111] transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-[#111] transition-colors">Templates</a>
              <a href="#" className="hover:text-[#111] transition-colors">Community</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-black/5 text-center">
            <p className="text-sm text-[#111]/30">⚡ Made for builders</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
