import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Zap, TrendingUp, Mail,
  Webhook, Bot, Share2, ChevronRight, Target, Sparkles
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// GrowthAutoLab Design System - Dynamic Growth SaaS 2025
const theme = {
  gradient: 'linear-gradient(135deg, #7759FF 0%, #3FB8FF 100%)',
  purple: '#7759FF',
  blue: '#3FB8FF',
  pink: '#FF4F8C',
  dark: '#101010',
  white: '#FFFFFF',
}

// Dynamic Gradient Background
function GradientBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden" style={{ background: theme.dark }}>
      {/* Gradient blobs */}
      <motion.div
        animate={{
          x: [0, 50, 0],
          y: [0, -30, 0],
          scale: [1, 1.2, 1],
        }}
        transition={{ duration: 15, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-0 left-[20%] w-[600px] h-[600px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(119, 89, 255, 0.3) 0%, transparent 70%)',
          filter: 'blur(80px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, -40, 0],
          y: [0, 40, 0],
          scale: [1, 1.15, 1],
        }}
        transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-0 right-[10%] w-[500px] h-[500px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(63, 184, 255, 0.25) 0%, transparent 70%)',
          filter: 'blur(70px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, 30, 0],
          y: [0, 20, 0],
        }}
        transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] h-[400px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(255, 79, 140, 0.15) 0%, transparent 70%)',
          filter: 'blur(60px)'
        }}
      />
    </div>
  )
}

// Funnel Illustration
function FunnelIllustration() {
  const stages = [
    { width: 180, label: 'Visitors', count: '10K' },
    { width: 140, label: 'Leads', count: '2.5K' },
    { width: 100, label: 'Qualified', count: '800' },
    { width: 60, label: 'Customers', count: '200' },
  ]

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.8, delay: 0.5 }}
      className="flex flex-col items-center gap-2"
    >
      {stages.map((stage, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, scaleX: 0 }}
          animate={{ opacity: 1, scaleX: 1 }}
          transition={{ delay: 0.6 + i * 0.15, duration: 0.4 }}
          className="relative h-10 rounded-lg flex items-center justify-center"
          style={{
            width: stage.width,
            background: i === stages.length - 1 ? theme.gradient : 'rgba(255,255,255,0.1)',
            border: '1px solid rgba(255,255,255,0.1)'
          }}
        >
          <span className="text-xs font-medium text-white/80">{stage.count}</span>
          <span className="absolute -right-20 text-xs text-white/40">{stage.label}</span>
        </motion.div>
      ))}
    </motion.div>
  )
}

// Glass Card Component
function GlassCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`bg-white/90 backdrop-blur-xl rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.08)] ${className}`}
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
      initial={{ opacity: 0, y: 50 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: EASE_OUT }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -8, transition: { duration: 0.2 } }}
          className="group relative overflow-hidden"
        >
          {/* Gradient border wrapper */}
          <div
            className="p-[1px] rounded-2xl"
            style={{
              background: 'linear-gradient(135deg, rgba(119,89,255,0.3), rgba(63,184,255,0.3))'
            }}
          >
            <div className="bg-white rounded-2xl p-6 h-full">
              <div className="flex items-center gap-2 mb-4">
                <span
                  className="px-3 py-1 text-xs font-semibold rounded-full text-white"
                  style={{ background: theme.gradient }}
                >
                  Growth
                </span>
                <span className="px-3 py-1 text-xs font-semibold rounded-full bg-[#FF4F8C]/10 text-[#FF4F8C]">
                  Automation
                </span>
              </div>

              <h3 className="text-xl font-bold text-[#101010] mb-3 line-clamp-2 group-hover:bg-gradient-to-r group-hover:from-[#7759FF] group-hover:to-[#3FB8FF] group-hover:bg-clip-text group-hover:text-transparent transition-all duration-300" style={{ fontFamily: "'Manrope', sans-serif" }}>
                {article.title}
              </h3>

              <p className="text-[#101010]/50 text-sm leading-relaxed mb-4 line-clamp-2">
                {article.meta_description || 'Learn growth automation strategies...'}
              </p>

              <div className="flex items-center justify-between pt-4 border-t border-black/5">
                <div className="flex items-center gap-3 text-xs text-[#101010]/40">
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
                <div
                  className="w-8 h-8 rounded-full flex items-center justify-center group-hover:scale-110 transition-transform"
                  style={{ background: theme.gradient }}
                >
                  <ArrowRight size={14} className="text-white" />
                </div>
              </div>
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Playbook Card
function PlaybookCard({ icon: Icon, title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -6, scale: 1.02 }}
      className="relative p-[1px] rounded-2xl cursor-pointer"
      style={{
        background: 'linear-gradient(135deg, rgba(119,89,255,0.2), rgba(63,184,255,0.2))'
      }}
    >
      <div className="bg-white/95 backdrop-blur-xl rounded-2xl p-6 h-full">
        <div
          className="w-12 h-12 rounded-xl flex items-center justify-center mb-4"
          style={{ background: theme.gradient }}
        >
          <Icon size={22} className="text-white" />
        </div>
        <h3 className="text-lg font-bold text-[#101010] mb-2" style={{ fontFamily: "'Manrope', sans-serif" }}>{title}</h3>
        <p className="text-sm text-[#101010]/50 leading-relaxed">{description}</p>
      </div>
    </motion.div>
  )
}

// Automation Block
function AutomationBlock({ icon: Icon, title, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      whileInView={{ opacity: 1, scale: 1 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      whileHover={{ scale: 1.05 }}
      className="flex flex-col items-center gap-3 p-4 rounded-xl bg-white/50 border border-black/5 cursor-pointer"
    >
      <div
        className="w-10 h-10 rounded-lg flex items-center justify-center"
        style={{ background: 'linear-gradient(135deg, rgba(119,89,255,0.1), rgba(63,184,255,0.1))' }}
      >
        <Icon size={18} className="text-[#7759FF]" strokeWidth={1.5} />
      </div>
      <span className="text-xs font-medium text-[#101010]/70">{title}</span>
    </motion.div>
  )
}

// Community Tip
function CommunityTip({ tip, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      whileInView={{ opacity: 1, x: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="p-4 bg-white/50 rounded-xl border border-black/5"
    >
      <p className="text-sm text-[#101010]/70 leading-relaxed">{tip}</p>
    </motion.div>
  )
}

export default function GrowthAutoLab() {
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
      const res = await blogApi.getArticles('growthautolab.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#F8F8F8]" style={{ fontFamily: "'Manrope', 'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden">
        <GradientBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full mb-8"
            style={{
              background: 'rgba(255,255,255,0.1)',
              border: '1px solid rgba(255,255,255,0.15)',
              backdropFilter: 'blur(10px)'
            }}
          >
            <Zap size={14} className="text-[#FF4F8C]" />
            <span className="text-sm text-white/80 font-medium">Growth Automation</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.1 }}
            className="text-4xl md:text-6xl lg:text-7xl font-extrabold text-white mb-6 tracking-tight leading-tight"
          >
            Automate your growth.
            <br />
            <span
              className="bg-clip-text text-transparent"
              style={{ backgroundImage: theme.gradient }}
            >
              Skip the enterprise bill.
            </span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg text-white/50 max-w-lg mx-auto mb-10"
          >
            Marketing automation playbooks for indie hackers and small teams.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <motion.a
              href="#playbooks"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-full text-white font-bold"
              style={{
                background: 'rgba(255,255,255,0.1)',
                border: '1px solid rgba(255,255,255,0.2)',
                backdropFilter: 'blur(10px)'
              }}
            >
              <Zap size={18} />
              Get Playbooks
            </motion.a>
          </motion.div>

          {/* Funnel Illustration */}
          <div className="mt-16">
            <FunnelIllustration />
          </div>
        </motion.div>
      </section>

      {/* Growth Playbooks */}
      <section id="playbooks" className="py-24">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#101010] mb-3">Growth Playbooks</h2>
            <p className="text-[#101010]/50">Proven automation strategies</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <PlaybookCard
              icon={Mail}
              title="Cold Outreach Automation"
              description="Automate personalized cold emails at scale with AI-powered sequences."
              delay={0.1}
            />
            <PlaybookCard
              icon={Target}
              title="Lead Scoring Toolchains"
              description="Build intelligent lead scoring with webhooks and ML models."
              delay={0.15}
            />
            <PlaybookCard
              icon={Share2}
              title="Content Repurposing"
              description="Turn one piece of content into 10 with automated workflows."
              delay={0.2}
            />
          </div>
        </div>
      </section>

      {/* Automation Blocks */}
      <section className="py-24 bg-white/50">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#101010] mb-3">Automation Blocks</h2>
            <p className="text-[#101010]/50">Building blocks for your growth stack</p>
          </motion.div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <AutomationBlock icon={Mail} title="Email Trigger" delay={0.1} />
            <AutomationBlock icon={Webhook} title="Webhook Listener" delay={0.15} />
            <AutomationBlock icon={Bot} title="LLM Content Block" delay={0.2} />
            <AutomationBlock icon={Share2} title="Multi-channel" delay={0.25} />
          </div>
        </div>
      </section>

      {/* Latest Articles */}
      <section className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-bold text-[#101010] mb-2">Latest Insights</h2>
              <p className="text-[#101010]/50">Fresh growth strategies</p>
            </div>
            <Link
              to="/dashboard"
              className="text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all bg-clip-text text-transparent"
              style={{ backgroundImage: theme.gradient }}
            >
              View all <ChevronRight size={16} className="text-[#7759FF]" />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-8 h-8 rounded-full"
                style={{
                  border: '2px solid transparent',
                  borderTopColor: theme.purple,
                  borderRightColor: theme.blue
                }}
              />
            </div>
          ) : articles.length === 0 ? (
            <GlassCard className="p-16 text-center">
              <TrendingUp size={48} className="mx-auto mb-4 text-[#101010]/20" strokeWidth={1} />
              <h3 className="text-xl font-bold text-[#101010] mb-2">No articles yet</h3>
              <p className="text-[#101010]/50">Growth content coming soon...</p>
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

      {/* Community Tips */}
      <section className="py-24 bg-white/50">
        <div className="max-w-3xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#101010] mb-3">Community Tips</h2>
            <p className="text-[#101010]/50">Quick wins from the community</p>
          </motion.div>

          <div className="space-y-4">
            <CommunityTip tip="🚀 Use Zapier + OpenAI to auto-generate Twitter threads from blog posts." delay={0.1} />
            <CommunityTip tip="💡 Set up a webhook to Slack whenever a trial converts — celebrate wins!" delay={0.15} />
            <CommunityTip tip="📈 A/B test subject lines with AI — 10 variations, let data decide." delay={0.2} />
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer
        className="py-12"
        style={{ background: 'linear-gradient(180deg, #101010 0%, #050505 100%)' }}
      >
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div
                className="w-8 h-8 rounded-xl flex items-center justify-center"
                style={{ background: theme.gradient }}
              >
                <Zap size={16} className="text-white" />
              </div>
              <span className="font-bold text-white">GrowthAutoLab</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-white/30">
              <Link to="/dashboard" className="hover:text-white transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-white transition-colors">Twitter</a>
              <a href="#" className="hover:text-white transition-colors">Discord</a>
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
