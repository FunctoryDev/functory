import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Bot, Cpu, Brain,
  GitBranch, Database, ChevronRight, Sparkles, Workflow, Boxes
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// AgentToolFoundry Design System - Neon AI Futuristic 2025
const theme = {
  dark: '#050505',
  neonTurquoise: '#4FFFE3',
  neonViolet: '#A770FF',
  gray: '#C7C7C7',
  white: '#FFFFFF',
}

// Agent Graph Background
function AgentGraphBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      {/* Neon glow effects */}
      <motion.div
        animate={{
          x: [0, 30, 0],
          y: [0, -20, 0],
          opacity: [0.2, 0.4, 0.2]
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[20%] left-[15%] w-[400px] h-[400px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(79, 255, 227, 0.15) 0%, transparent 70%)',
          filter: 'blur(60px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, -25, 0],
          y: [0, 25, 0],
          opacity: [0.15, 0.3, 0.15]
        }}
        transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-[20%] right-[20%] w-[350px] h-[350px] rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(167, 112, 255, 0.15) 0%, transparent 70%)',
          filter: 'blur(50px)'
        }}
      />

      {/* Subtle grid */}
      <div
        className="absolute inset-0 opacity-[0.02]"
        style={{
          backgroundImage: `linear-gradient(${theme.neonTurquoise} 1px, transparent 1px), linear-gradient(90deg, ${theme.neonTurquoise} 1px, transparent 1px)`,
          backgroundSize: '60px 60px',
        }}
      />
    </div>
  )
}

// Agent Workflow Illustration
function AgentWorkflowIllustration() {
  const nodes = [
    { x: 80, y: 80, label: 'Agent', color: theme.neonTurquoise },
    { x: 200, y: 50, label: 'Tool', color: theme.neonViolet },
    { x: 200, y: 110, label: 'Memory', color: theme.neonTurquoise },
    { x: 320, y: 80, label: 'Output', color: theme.neonViolet },
  ]

  const connections = [
    [0, 1], [0, 2], [1, 3], [2, 3]
  ]

  return (
    <motion.svg
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1, delay: 0.5 }}
      viewBox="0 0 400 160"
      className="w-full max-w-md mx-auto"
    >
      <defs>
        <linearGradient id="neonGradient" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor={theme.neonTurquoise} />
          <stop offset="100%" stopColor={theme.neonViolet} />
        </linearGradient>
        <filter id="neonGlow">
          <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
          <feMerge>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>
      </defs>

      {/* Connections */}
      {connections.map(([from, to], i) => (
        <motion.line
          key={i}
          x1={nodes[from].x}
          y1={nodes[from].y}
          x2={nodes[to].x}
          y2={nodes[to].y}
          stroke="url(#neonGradient)"
          strokeWidth="1"
          strokeOpacity="0.4"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ delay: 0.8 + i * 0.15, duration: 0.5 }}
        />
      ))}

      {/* Animated particles */}
      {connections.map(([from, to], i) => (
        <motion.circle
          key={`particle-${i}`}
          r="3"
          fill={i % 2 === 0 ? theme.neonTurquoise : theme.neonViolet}
          filter="url(#neonGlow)"
          initial={{ opacity: 0 }}
          animate={{
            cx: [nodes[from].x, nodes[to].x],
            cy: [nodes[from].y, nodes[to].y],
            opacity: [0, 1, 0]
          }}
          transition={{
            duration: 2,
            delay: i * 0.4,
            repeat: Infinity,
            repeatDelay: 1.5
          }}
        />
      ))}

      {/* Nodes */}
      {nodes.map((node, i) => (
        <motion.g key={i}>
          <motion.circle
            cx={node.x}
            cy={node.y}
            r="20"
            fill={theme.dark}
            stroke={node.color}
            strokeWidth="1.5"
            filter="url(#neonGlow)"
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: 0.6 + i * 0.1, duration: 0.4 }}
          />
          <motion.text
            x={node.x}
            y={node.y + 40}
            textAnchor="middle"
            fill={theme.gray}
            fontSize="10"
            fontWeight="500"
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.6 }}
            transition={{ delay: 0.8 + i * 0.1 }}
          >
            {node.label}
          </motion.text>
        </motion.g>
      ))}
    </motion.svg>
  )
}

// Dark Glass Card
function DarkGlassCard({ children, className = "", delay = 0, glow = false }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`relative rounded-2xl ${className}`}
      style={{
        background: 'rgba(255,255,255,0.03)',
        border: '1px solid rgba(255,255,255,0.08)',
        boxShadow: glow ? '0 0 40px -10px rgba(79, 255, 227, 0.2)' : 'none'
      }}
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
          className="group relative rounded-2xl overflow-hidden"
          style={{
            background: 'rgba(255,255,255,0.02)',
            border: '1px solid rgba(255,255,255,0.08)'
          }}
        >
          {/* Neon top line */}
          <div
            className="h-0.5"
            style={{
              background: `linear-gradient(90deg, ${theme.neonTurquoise}, ${theme.neonViolet})`
            }}
          />

          <div className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <span
                className="px-3 py-1 text-xs font-semibold rounded-full"
                style={{
                  background: 'rgba(79, 255, 227, 0.1)',
                  color: theme.neonTurquoise
                }}
              >
                Agent
              </span>
              <span
                className="px-3 py-1 text-xs font-semibold rounded-full"
                style={{
                  background: 'rgba(167, 112, 255, 0.1)',
                  color: theme.neonViolet
                }}
              >
                Tooling
              </span>
            </div>

            <h3 className="text-lg font-semibold text-white mb-3 line-clamp-2 group-hover:text-[#4FFFE3] transition-colors" style={{ fontFamily: "'Space Grotesk', 'Inter', sans-serif" }}>
              {article.title}
            </h3>

            <p className="text-white/40 text-sm leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Explore AI agent architectures...'}
            </p>

            <div className="flex items-center justify-between pt-4 border-t border-white/5">
              <div className="flex items-center gap-3 text-xs text-white/30">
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
              <div
                className="w-8 h-8 rounded-full flex items-center justify-center group-hover:shadow-[0_0_20px_rgba(79,255,227,0.4)] transition-all"
                style={{
                  background: `linear-gradient(135deg, ${theme.neonTurquoise}, ${theme.neonViolet})`
                }}
              >
                <ArrowRight size={14} className="text-[#050505]" />
              </div>
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Tool Card
function ToolCard({ icon: Icon, title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -6, boxShadow: '0 0 40px -10px rgba(79, 255, 227, 0.3)' }}
      className="relative rounded-xl p-6 cursor-pointer transition-all"
      style={{
        background: 'rgba(255,255,255,0.02)',
        border: '1px solid rgba(255,255,255,0.08)'
      }}
    >
      <div
        className="w-10 h-10 rounded-lg flex items-center justify-center mb-4"
        style={{
          background: 'rgba(79, 255, 227, 0.1)',
          boxShadow: '0 0 20px -5px rgba(79, 255, 227, 0.3)'
        }}
      >
        <Icon size={18} className="text-[#4FFFE3]" strokeWidth={1.5} />
      </div>
      <h3 className="text-base font-semibold text-white mb-2" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>{title}</h3>
      <p className="text-sm text-white/40 leading-relaxed">{description}</p>
    </motion.div>
  )
}

// Pattern Card
function PatternCard({ title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      whileInView={{ opacity: 1, x: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="flex items-start gap-4 p-4 rounded-xl"
      style={{
        background: 'rgba(255,255,255,0.02)',
        border: '1px solid rgba(255,255,255,0.05)'
      }}
    >
      <div
        className="w-2 h-2 rounded-full mt-2 shrink-0"
        style={{
          background: theme.neonTurquoise,
          boxShadow: `0 0 10px ${theme.neonTurquoise}`
        }}
      />
      <div>
        <h4 className="text-sm font-semibold text-white mb-1" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>{title}</h4>
        <p className="text-xs text-white/40">{description}</p>
      </div>
    </motion.div>
  )
}

export default function AgentToolFoundry() {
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
      const res = await blogApi.getArticles('agenttoolfoundry.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen" style={{ background: theme.dark, fontFamily: "'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden">
        <AgentGraphBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full mb-8"
            style={{
              background: 'rgba(79, 255, 227, 0.1)',
              border: '1px solid rgba(79, 255, 227, 0.2)'
            }}
          >
            <Bot size={14} style={{ color: theme.neonTurquoise }} />
            <span className="text-sm font-medium" style={{ color: theme.neonTurquoise }}>AI Agent Tooling</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-4xl md:text-6xl lg:text-7xl font-semibold text-white mb-6 tracking-tight"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            Build, understand and master
            <br />
            <span
              className="bg-clip-text text-transparent"
              style={{
                backgroundImage: `linear-gradient(135deg, ${theme.neonTurquoise}, ${theme.neonViolet})`
              }}
            >
              AI agent tooling.
            </span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg max-w-lg mx-auto mb-10"
            style={{ color: 'rgba(255,255,255,0.4)' }}
          >
            Agent frameworks, tool calling, memory systems, and orchestration patterns.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <motion.a
              href="#tools"
              whileHover={{ scale: 1.02, y: -2, boxShadow: `0 0 40px -5px ${theme.neonTurquoise}` }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-xl font-semibold"
              style={{
                background: theme.neonTurquoise,
                color: theme.dark
              }}
            >
              Explore Tools
              <ArrowRight size={18} />
            </motion.a>
          </motion.div>

          {/* Agent Workflow Illustration */}
          <div className="mt-16">
            <AgentWorkflowIllustration />
          </div>
        </motion.div>
      </section>

      {/* Agent Tools Library */}
      <section id="tools" className="py-24">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-white mb-3" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>Agent Tools Library</h2>
            <p style={{ color: 'rgba(255,255,255,0.4)' }}>Core components for building AI agents</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <ToolCard
              icon={Cpu}
              title="Tool Calling APIs"
              description="Implement function calling with structured outputs."
              delay={0.1}
            />
            <ToolCard
              icon={Database}
              title="Memory Frameworks"
              description="Vector stores, conversation history, and retrieval."
              delay={0.15}
            />
            <ToolCard
              icon={Brain}
              title="Planning Architectures"
              description="Task decomposition and multi-step reasoning."
              delay={0.2}
            />
            <ToolCard
              icon={Boxes}
              title="Execution Backends"
              description="Sandboxed code execution and tool runners."
              delay={0.25}
            />
          </div>
        </div>
      </section>

      {/* Agent Patterns */}
      <section className="py-24" style={{ background: 'rgba(255,255,255,0.01)' }}>
        <div className="max-w-3xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-semibold text-white mb-3" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>Agent Patterns</h2>
            <p style={{ color: 'rgba(255,255,255,0.4)' }}>Modern agent architectures explained</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <PatternCard title="ReAct" description="Reasoning and acting in an interleaved manner." delay={0.1} />
            <PatternCard title="Reflexion" description="Self-reflection and iterative improvement." delay={0.15} />
            <PatternCard title="Multi-Agent Brokering" description="Coordinating specialized agents." delay={0.2} />
            <PatternCard title="Planner-Executor" description="Separating planning from execution." delay={0.25} />
          </div>
        </div>
      </section>

      {/* Tutorials */}
      <section className="py-24">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-semibold text-white mb-2" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>Tutorials</h2>
              <p style={{ color: 'rgba(255,255,255,0.4)' }}>Deep dives into agent tooling</p>
            </div>
            <Link
              to="/dashboard"
              className="text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all"
              style={{ color: theme.neonTurquoise }}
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
                  border: `2px solid ${theme.neonTurquoise}`,
                  borderTopColor: 'transparent'
                }}
              />
            </div>
          ) : articles.length === 0 ? (
            <DarkGlassCard className="p-16 text-center" glow>
              <Bot size={48} className="mx-auto mb-4" style={{ color: 'rgba(255,255,255,0.2)' }} strokeWidth={1} />
              <h3 className="text-xl font-semibold text-white mb-2">No tutorials yet</h3>
              <p style={{ color: 'rgba(255,255,255,0.4)' }}>Agent tooling content coming soon...</p>
            </DarkGlassCard>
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
      <footer className="py-12" style={{ background: '#020202' }}>
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div
                className="w-8 h-8 rounded-lg flex items-center justify-center"
                style={{
                  background: `linear-gradient(135deg, ${theme.neonTurquoise}, ${theme.neonViolet})`,
                  boxShadow: `0 0 20px -5px ${theme.neonTurquoise}`
                }}
              >
                <Bot size={16} className="text-[#050505]" />
              </div>
              <span className="font-semibold text-white" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>AgentToolFoundry</span>
            </div>
            <div className="flex items-center gap-6 text-sm" style={{ color: 'rgba(255,255,255,0.3)' }}>
              <Link to="/dashboard" className="hover:text-[#4FFFE3] transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-[#4FFFE3] transition-colors">GitHub</a>
              <a href="#" className="hover:text-[#4FFFE3] transition-colors">Discord</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-white/5 text-center">
            <p className="text-xs" style={{ color: 'rgba(255,255,255,0.2)' }}>Powered by Blogs Zombies v2 — AI Content Generation</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
