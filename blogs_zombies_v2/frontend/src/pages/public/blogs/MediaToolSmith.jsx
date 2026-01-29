import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Video, Mic, Film,
  AudioWaveform, Play, ChevronRight, Sparkles, Layers, Workflow
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// MediaToolSmith Design System - Creative & Colorful
const theme = {
  magenta: '#FF4F9E',
  yellow: '#FFE169',
  dark: '#0A0A1A',
  light: '#F2F2F2',
  gradient: 'linear-gradient(135deg, #FF4F9E 0%, #FFE169 100%)',
}

// Creative Background with gradient blobs
function CreativeBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden" style={{ background: theme.dark }}>
      {/* Gradient overlay */}
      <div
        className="absolute inset-0 opacity-30"
        style={{
          background: 'radial-gradient(ellipse at top left, rgba(255, 79, 158, 0.3) 0%, transparent 50%), radial-gradient(ellipse at bottom right, rgba(255, 225, 105, 0.2) 0%, transparent 50%)'
        }}
      />

      {/* Animated blobs */}
      <motion.div
        animate={{
          x: [0, 40, 0],
          y: [0, -30, 0],
          scale: [1, 1.1, 1],
          rotate: [0, 5, 0]
        }}
        transition={{ duration: 15, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-0 left-[20%] w-[500px] h-[500px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(255, 79, 158, 0.25) 0%, transparent 70%)',
          filter: 'blur(60px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, -30, 0],
          y: [0, 40, 0],
          scale: [1, 1.15, 1],
          rotate: [0, -5, 0]
        }}
        transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-0 right-[10%] w-[400px] h-[400px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(255, 225, 105, 0.2) 0%, transparent 70%)',
          filter: 'blur(50px)'
        }}
      />
    </div>
  )
}

// Media Icons Illustration
function MediaIconsIllustration() {
  const icons = [
    { Icon: Video, x: 0, delay: 0 },
    { Icon: Mic, x: 80, delay: 0.1 },
    { Icon: Film, x: 160, delay: 0.2 },
    { Icon: AudioWaveform, x: 240, delay: 0.3 },
  ]

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.8, delay: 0.5 }}
      className="flex items-center justify-center gap-6 md:gap-10"
    >
      {icons.map(({ Icon, delay }, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 20, scale: 0.8 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ delay: 0.6 + delay, duration: 0.5 }}
          whileHover={{ y: -8, scale: 1.1, transition: { duration: 0.2 } }}
          className="w-16 h-16 md:w-20 md:h-20 rounded-2xl flex items-center justify-center cursor-pointer"
          style={{
            background: i % 2 === 0
              ? 'linear-gradient(135deg, rgba(255, 79, 158, 0.2) 0%, rgba(255, 79, 158, 0.1) 100%)'
              : 'linear-gradient(135deg, rgba(255, 225, 105, 0.2) 0%, rgba(255, 225, 105, 0.1) 100%)',
            border: '1px solid rgba(255, 255, 255, 0.1)'
          }}
        >
          <Icon size={28} className={i % 2 === 0 ? 'text-[#FF4F9E]' : 'text-[#FFE169]'} strokeWidth={1.5} />
        </motion.div>
      ))}
    </motion.div>
  )
}

// Creative Card Component
function CreativeCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`bg-white rounded-[24px] shadow-[0_8px_32px_rgba(0,0,0,0.06)] ${className}`}
    >
      {children}
    </motion.div>
  )
}

// Article Card
function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })
  const isEven = index % 2 === 0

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
          className="group bg-white rounded-[24px] overflow-hidden shadow-[0_4px_24px_rgba(0,0,0,0.04)] hover:shadow-[0_20px_50px_rgba(255,79,158,0.15)] transition-all duration-300"
        >
          {/* Gradient header */}
          <div
            className="h-2"
            style={{
              background: isEven ? theme.gradient : 'linear-gradient(135deg, #FFE169 0%, #FF4F9E 100%)'
            }}
          />

          <div className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <span
                className="px-3 py-1 text-xs font-semibold rounded-full text-white"
                style={{ background: theme.magenta }}
              >
                Creator Tools
              </span>
              <span className="px-3 py-1 text-xs font-semibold rounded-full bg-[#FFE169]/20 text-[#0A0A1A]">
                Automation
              </span>
            </div>

            <h3 className="text-xl font-semibold text-[#0A0A1A] mb-3 line-clamp-2 group-hover:text-[#FF4F9E] transition-colors" style={{ fontFamily: "'Poppins', sans-serif" }}>
              {article.title}
            </h3>

            <p className="text-[#0A0A1A]/50 text-sm leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Discover modern creator tools and workflows...'}
            </p>

            <div className="flex items-center justify-between pt-4 border-t border-black/5">
              <div className="flex items-center gap-3 text-xs text-[#0A0A1A]/40">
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
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Tool Card
function ToolCard({ icon: Icon, title, description, color, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -6, scale: 1.02 }}
      className="bg-white rounded-[20px] p-6 shadow-[0_4px_20px_rgba(0,0,0,0.04)] cursor-pointer"
    >
      <div
        className="w-12 h-12 rounded-2xl flex items-center justify-center mb-4"
        style={{
          background: color === 'magenta'
            ? 'linear-gradient(135deg, rgba(255, 79, 158, 0.15) 0%, rgba(255, 79, 158, 0.05) 100%)'
            : 'linear-gradient(135deg, rgba(255, 225, 105, 0.3) 0%, rgba(255, 225, 105, 0.1) 100%)'
        }}
      >
        <Icon size={22} className={color === 'magenta' ? 'text-[#FF4F9E]' : 'text-[#D4A500]'} strokeWidth={1.5} />
      </div>
      <h3 className="text-lg font-semibold text-[#0A0A1A] mb-2" style={{ fontFamily: "'Poppins', sans-serif" }}>{title}</h3>
      <p className="text-sm text-[#0A0A1A]/50 leading-relaxed">{description}</p>
    </motion.div>
  )
}

// Pipeline Step
function PipelineStep({ label, isLast, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      whileInView={{ opacity: 1, x: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="flex items-center"
    >
      <div
        className="px-5 py-3 rounded-xl text-sm font-medium text-white"
        style={{ background: theme.gradient }}
      >
        {label}
      </div>
      {!isLast && (
        <motion.div
          initial={{ scaleX: 0 }}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 0.3, delay: delay + 0.2 }}
          className="w-8 h-0.5 bg-gradient-to-r from-[#FF4F9E] to-[#FFE169]/50 mx-2"
          style={{ transformOrigin: 'left' }}
        />
      )}
    </motion.div>
  )
}

// Workflow Card
function WorkflowCard({ title, steps, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="bg-white rounded-[20px] p-5 shadow-[0_4px_20px_rgba(0,0,0,0.04)]"
    >
      <h4 className="text-sm font-semibold text-[#0A0A1A] mb-3" style={{ fontFamily: "'Poppins', sans-serif" }}>{title}</h4>
      <div className="flex items-center gap-2 text-xs text-[#0A0A1A]/40">
        {steps.map((step, i) => (
          <span key={i} className="flex items-center">
            {step}
            {i < steps.length - 1 && <ArrowRight size={10} className="mx-1 text-[#FF4F9E]" />}
          </span>
        ))}
      </div>
    </motion.div>
  )
}

export default function MediaToolSmith() {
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
      const res = await blogApi.getArticles('mediatoolsmith.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#F2F2F2]" style={{ fontFamily: "'Poppins', 'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden">
        <CreativeBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full mb-8"
            style={{
              background: 'rgba(255, 255, 255, 0.1)',
              border: '1px solid rgba(255, 255, 255, 0.15)',
              backdropFilter: 'blur(10px)'
            }}
          >
            <Sparkles size={14} className="text-[#FFE169]" />
            <span className="text-sm text-white/80 font-medium">For Modern Creators</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-4xl md:text-6xl lg:text-7xl font-semibold text-white mb-6 tracking-tight leading-tight"
          >
            Tools, Automations
            <br />
            <span
              className="bg-clip-text text-transparent"
              style={{ backgroundImage: theme.gradient }}
            >
              & Insights
            </span>
            {' '}for Creators.
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg text-white/50 max-w-lg mx-auto mb-10"
          >
            Media pipelines, video automation, and creative workflows for the modern age.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <motion.a
              href="#tools"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-[24px] text-white font-semibold"
              style={{
                background: theme.gradient,
                boxShadow: '0 20px 40px -10px rgba(255, 79, 158, 0.4)'
              }}
            >
              <Play size={18} />
              Explore Tools
            </motion.a>
          </motion.div>

          {/* Media Icons Illustration */}
          <div className="mt-20">
            <MediaIconsIllustration />
          </div>
        </motion.div>
      </section>

      {/* Modern Creator Tools */}
      <section id="tools" className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#0A0A1A] mb-3">Modern Creator Tools</h2>
            <p className="text-[#0A0A1A]/50">Essential tools for content production</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <ToolCard
              icon={Video}
              title="Video Pipeline"
              description="Automate video processing, transcoding, and delivery at scale."
              color="magenta"
              delay={0.1}
            />
            <ToolCard
              icon={Mic}
              title="Audio Engine"
              description="Process, enhance, and distribute audio content effortlessly."
              color="yellow"
              delay={0.2}
            />
            <ToolCard
              icon={Layers}
              title="Asset Manager"
              description="Organize and version your creative assets intelligently."
              color="magenta"
              delay={0.3}
            />
          </div>
        </div>
      </section>

      {/* Automation Pipelines */}
      <section className="py-24 bg-white">
        <div className="max-w-4xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#0A0A1A] mb-3">Automation Pipelines</h2>
            <p className="text-[#0A0A1A]/50">Streamline your creative workflows</p>
          </motion.div>

          <div className="flex flex-wrap items-center justify-center gap-2 mb-12">
            {['Input', 'Process', 'Transform', 'Export'].map((step, i) => (
              <PipelineStep key={step} label={step} isLast={i === 3} delay={i * 0.1} />
            ))}
          </div>
        </div>
      </section>

      {/* Creator Tools Articles */}
      <section className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-semibold text-[#0A0A1A] mb-2">Latest Insights</h2>
              <p className="text-[#0A0A1A]/50">Tutorials and guides for creators</p>
            </div>
            <Link
              to="/dashboard"
              className="text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all"
              style={{ color: theme.magenta }}
            >
              View all <ChevronRight size={16} />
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
                  borderTopColor: theme.magenta,
                  borderRightColor: theme.yellow
                }}
              />
            </div>
          ) : articles.length === 0 ? (
            <CreativeCard className="p-16 text-center">
              <Video size={48} className="mx-auto mb-4 text-[#0A0A1A]/20" strokeWidth={1} />
              <h3 className="text-xl font-semibold text-[#0A0A1A] mb-2">No content yet</h3>
              <p className="text-[#0A0A1A]/50">Creator tools content coming soon...</p>
            </CreativeCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Creator Workflow Library */}
      <section className="py-24 bg-white">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-[#0A0A1A] mb-3">Workflow Library</h2>
            <p className="text-[#0A0A1A]/50">Ready-to-use creative workflows</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <WorkflowCard title="YouTube Pipeline" steps={['Record', 'Edit', 'Thumbnail', 'Upload']} delay={0.1} />
            <WorkflowCard title="Podcast Flow" steps={['Record', 'Edit', 'Transcribe', 'Publish']} delay={0.15} />
            <WorkflowCard title="Social Clips" steps={['Source', 'Clip', 'Caption', 'Schedule']} delay={0.2} />
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12" style={{ background: theme.dark }}>
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div
                className="w-8 h-8 rounded-xl flex items-center justify-center"
                style={{ background: theme.gradient }}
              >
                <Video size={16} className="text-white" />
              </div>
              <span className="font-semibold text-white">MediaToolSmith</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-white/30">
              <Link to="/dashboard" className="hover:text-white transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-white transition-colors">YouTube</a>
              <a href="#" className="hover:text-white transition-colors">Discord</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-white/10 text-center">
            <p className="text-sm text-white/30">Made for creators, engineers & tool-makers.</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
