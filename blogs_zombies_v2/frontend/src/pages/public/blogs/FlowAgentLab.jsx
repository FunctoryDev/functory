import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, GitBranch, Workflow,
  Bot, Network, Sparkles, ChevronRight, Play
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// FlowAgentLab Design System - Fluid & Organic
const theme = {
  gradient: 'linear-gradient(135deg, #8B5CF6 0%, #06B6D4 50%, #10B981 100%)',
  purple: '#8B5CF6',
  teal: '#06B6D4',
  dark: '#111111',
  light: '#F4F4F4',
}

// Fluid Background with animated blobs
function FluidBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      {/* Large fluid shapes */}
      <motion.div
        animate={{
          x: [0, 50, 0],
          y: [0, -30, 0],
          scale: [1, 1.2, 1],
          rotate: [0, 10, 0]
        }}
        transition={{ duration: 20, repeat: Infinity, ease: "easeInOut" }}
        className="absolute -top-1/4 -left-1/4 w-[600px] h-[600px] rounded-full opacity-40"
        style={{
          background: 'radial-gradient(circle, rgba(139, 92, 246, 0.3) 0%, transparent 70%)',
          filter: 'blur(80px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, -40, 0],
          y: [0, 40, 0],
          scale: [1, 1.15, 1],
          rotate: [0, -15, 0]
        }}
        transition={{ duration: 25, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 -right-1/4 w-[500px] h-[500px] rounded-full opacity-30"
        style={{
          background: 'radial-gradient(circle, rgba(6, 182, 212, 0.4) 0%, transparent 70%)',
          filter: 'blur(60px)'
        }}
      />
      <motion.div
        animate={{
          x: [0, 30, 0],
          y: [0, 20, 0],
          scale: [1, 1.1, 1]
        }}
        transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-0 left-1/3 w-[400px] h-[400px] rounded-full opacity-20"
        style={{
          background: 'radial-gradient(circle, rgba(16, 185, 129, 0.3) 0%, transparent 70%)',
          filter: 'blur(70px)'
        }}
      />
    </div>
  )
}

// Agent Network Illustration
function AgentNetworkIllustration() {
  const nodes = [
    { x: 100, y: 150, label: 'Input', delay: 0 },
    { x: 200, y: 80, label: 'Agent 1', delay: 0.1 },
    { x: 200, y: 220, label: 'Agent 2', delay: 0.15 },
    { x: 320, y: 150, label: 'Router', delay: 0.2 },
    { x: 420, y: 80, label: 'LLM', delay: 0.25 },
    { x: 420, y: 220, label: 'Tools', delay: 0.3 },
    { x: 520, y: 150, label: 'Output', delay: 0.35 },
  ]

  const connections = [
    [0, 1], [0, 2], [1, 3], [2, 3], [3, 4], [3, 5], [4, 6], [5, 6]
  ]

  return (
    <motion.svg
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1 }}
      viewBox="0 0 600 300"
      className="w-full max-w-2xl mx-auto"
    >
      <defs>
        <linearGradient id="flowGradient" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#8B5CF6" />
          <stop offset="50%" stopColor="#06B6D4" />
          <stop offset="100%" stopColor="#10B981" />
        </linearGradient>
        <filter id="glow">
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
          stroke="url(#flowGradient)"
          strokeWidth="2"
          strokeOpacity="0.3"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ delay: 0.5 + i * 0.1, duration: 0.6 }}
        />
      ))}

      {/* Animated flow particles */}
      {connections.map(([from, to], i) => (
        <motion.circle
          key={`particle-${i}`}
          r="4"
          fill="url(#flowGradient)"
          filter="url(#glow)"
          initial={{ opacity: 0 }}
          animate={{
            cx: [nodes[from].x, nodes[to].x],
            cy: [nodes[from].y, nodes[to].y],
            opacity: [0, 1, 0]
          }}
          transition={{
            duration: 2,
            delay: i * 0.3,
            repeat: Infinity,
            repeatDelay: 1
          }}
        />
      ))}

      {/* Nodes */}
      {nodes.map((node, i) => (
        <motion.g key={i}>
          <motion.circle
            cx={node.x}
            cy={node.y}
            r="25"
            fill="#111"
            stroke="url(#flowGradient)"
            strokeWidth="2"
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: node.delay, duration: 0.5, ease: EASE_OUT }}
          />
          <motion.text
            x={node.x}
            y={node.y + 45}
            textAnchor="middle"
            fill="rgba(255,255,255,0.5)"
            fontSize="11"
            fontWeight="500"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: node.delay + 0.3 }}
          >
            {node.label}
          </motion.text>
        </motion.g>
      ))}
    </motion.svg>
  )
}

// Glass Card with gradient border
function FluidCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.6, delay, ease: EASE_OUT }}
      className={`relative p-[1px] rounded-3xl ${className}`}
      style={{
        background: 'linear-gradient(135deg, rgba(139,92,246,0.3), rgba(6,182,212,0.3), rgba(16,185,129,0.3))'
      }}
    >
      <div className="bg-white/90 backdrop-blur-xl rounded-3xl h-full">
        {children}
      </div>
    </motion.div>
  )
}

// Article Card with fluid design
function ArticleCard({ article, index }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-5%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 50, rotate: -1 }}
      animate={isInView ? { opacity: 1, y: 0, rotate: 0 } : {}}
      transition={{ duration: 0.6, delay: index * 0.1, ease: EASE_OUT }}
    >
      <Link to={`${article.slug}`}>
        <motion.article
          whileHover={{ y: -8, rotate: 1, transition: { duration: 0.3 } }}
          className="group relative overflow-hidden"
        >
          {/* Gradient border wrapper */}
          <div
            className="p-[1px] rounded-3xl"
            style={{
              background: 'linear-gradient(135deg, rgba(139,92,246,0.2), rgba(6,182,212,0.2))'
            }}
          >
            <div className="bg-white rounded-3xl p-6 h-full">
              {/* Floating gradient blob */}
              <div
                className="absolute top-0 right-0 w-32 h-32 rounded-full opacity-20 group-hover:opacity-40 transition-opacity duration-500"
                style={{
                  background: 'radial-gradient(circle, #8B5CF6 0%, transparent 70%)',
                  filter: 'blur(30px)',
                  transform: 'translate(30%, -30%)'
                }}
              />

              <div className="relative">
                <div className="flex items-center gap-2 mb-4">
                  <span
                    className="px-3 py-1 text-xs font-medium rounded-full text-white"
                    style={{ background: theme.gradient }}
                  >
                    AI Agents
                  </span>
                </div>

                <h3 className="text-xl font-bold text-[#111] mb-3 line-clamp-2 group-hover:bg-gradient-to-r group-hover:from-[#8B5CF6] group-hover:to-[#06B6D4] group-hover:bg-clip-text group-hover:text-transparent transition-all duration-300">
                  {article.title}
                </h3>

                <p className="text-gray-500 text-sm leading-relaxed mb-4 line-clamp-2">
                  {article.meta_description || 'Explore advanced AI agent architectures...'}
                </p>

                <div className="flex items-center justify-between pt-4 border-t border-gray-100">
                  <div className="flex items-center gap-3 text-xs text-gray-400">
                    <span className="flex items-center gap-1">
                      <Calendar size={12} />
                      {new Date(article.published_at || article.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                    </span>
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
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Architecture Card
function ArchitectureCard({ icon: Icon, title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -4, scale: 1.02 }}
      className="relative p-[1px] rounded-2xl"
      style={{
        background: 'linear-gradient(135deg, rgba(139,92,246,0.3), rgba(6,182,212,0.3))'
      }}
    >
      <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-6 h-full">
        <div
          className="w-12 h-12 rounded-xl flex items-center justify-center mb-4"
          style={{ background: theme.gradient }}
        >
          <Icon size={22} className="text-white" />
        </div>
        <h3 className="text-lg font-bold text-[#111] mb-2">{title}</h3>
        <p className="text-sm text-gray-500 leading-relaxed">{description}</p>
      </div>
    </motion.div>
  )
}

export default function FlowAgentLab() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const heroRef = useRef(null)
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] })
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 200])
  const heroOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  useEffect(() => {
    loadArticles()
  }, [])

  const loadArticles = async () => {
    try {
      const res = await blogApi.getArticles('flowagentlab.com', { limit: 6 })
      setArticles(res.data.articles || res.data || [])
    } catch (error) {
      console.error('Failed to load articles:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#111]" style={{ fontFamily: "'Sora', 'Inter', sans-serif" }}>
      {/* Hero Section */}
      <section ref={heroRef} className="relative min-h-screen flex items-center justify-center overflow-hidden">
        <FluidBackground />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-5xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.6 }}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full mb-8"
            style={{
              background: 'rgba(255,255,255,0.05)',
              border: '1px solid rgba(255,255,255,0.1)',
              backdropFilter: 'blur(10px)'
            }}
          >
            <Bot size={16} className="text-[#06B6D4]" />
            <span className="text-sm text-white/70 font-medium">Next-Gen AI Orchestration</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="text-5xl md:text-7xl lg:text-8xl font-bold text-white mb-6 tracking-tight leading-[0.95]"
          >
            Master The New Era
            <br />
            <span
              className="bg-clip-text text-transparent"
              style={{ backgroundImage: theme.gradient }}
            >
              of AI Agents.
            </span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            className="text-xl text-white/40 max-w-xl mx-auto mb-10"
          >
            Build intelligent workflows with autonomous agents and LLM orchestration.
          </motion.p>

          {/* CTA Button */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.6 }}
          >
            <motion.a
              href="#architectures"
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-full text-white font-semibold"
              style={{
                background: 'rgba(255,255,255,0.1)',
                border: '1px solid rgba(255,255,255,0.2)',
                backdropFilter: 'blur(10px)'
              }}
            >
              <Play size={18} />
              Explore Flows
            </motion.a>
          </motion.div>

          {/* Agent Network Illustration */}
          <div className="mt-16">
            <AgentNetworkIllustration />
          </div>
        </motion.div>
      </section>

      {/* Agent Architectures Section */}
      <section id="architectures" className="py-24 relative">
        <div className="absolute inset-0 bg-gradient-to-b from-[#111] via-[#1a1a1a] to-[#111]" />

        <div className="relative z-10 max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2
              className="text-4xl font-bold mb-4 bg-clip-text text-transparent"
              style={{ backgroundImage: theme.gradient }}
            >
              Agent Architectures
            </h2>
            <p className="text-white/40">Modern patterns for AI orchestration</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <ArchitectureCard
              icon={GitBranch}
              title="Multi-Agent Systems"
              description="Coordinate multiple specialized agents working together on complex tasks."
              delay={0.1}
            />
            <ArchitectureCard
              icon={Workflow}
              title="Flow Orchestration"
              description="Design and execute sophisticated workflows with conditional logic."
              delay={0.2}
            />
            <ArchitectureCard
              icon={Network}
              title="LLM Pipelines"
              description="Chain language models for enhanced reasoning and capabilities."
              delay={0.3}
            />
          </div>
        </div>
      </section>

      {/* Latest Articles */}
      <section className="py-24 bg-[#F4F4F4]">
        <div className="max-w-6xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="flex items-end justify-between mb-12"
          >
            <div>
              <h2 className="text-3xl font-bold text-[#111] mb-2">Flow Insights</h2>
              <p className="text-gray-500">Latest in AI agent development</p>
            </div>
            <Link
              to="/dashboard"
              className="text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all bg-clip-text text-transparent"
              style={{ backgroundImage: theme.gradient }}
            >
              View all <ChevronRight size={16} className="text-[#8B5CF6]" />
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
                  borderTopColor: '#8B5CF6',
                  borderRightColor: '#06B6D4'
                }}
              />
            </div>
          ) : articles.length === 0 ? (
            <FluidCard className="p-16 text-center">
              <Bot size={48} className="mx-auto mb-4 text-gray-300" strokeWidth={1} />
              <h3 className="text-xl font-bold text-[#111] mb-2">No flows yet</h3>
              <p className="text-gray-500">Agent architecture content coming soon...</p>
            </FluidCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Newsletter */}
      <section className="py-24 relative overflow-hidden">
        <FluidBackground />
        <div className="relative z-10 max-w-2xl mx-auto px-6 text-center">
          <FluidCard className="p-12">
            <Sparkles size={32} className="mx-auto mb-4 text-[#8B5CF6]" />
            <h3 className="text-2xl font-bold text-[#111] mb-2">Stay in the Flow</h3>
            <p className="text-gray-500 mb-6">Get weekly insights on AI agents and orchestration</p>
            <div className="flex gap-3">
              <input
                type="email"
                placeholder="your@email.com"
                className="flex-1 px-4 py-3 rounded-xl border border-gray-200 focus:outline-none focus:border-[#8B5CF6] transition-colors"
              />
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="px-6 py-3 rounded-xl text-white font-medium"
                style={{ background: theme.gradient }}
              >
                Subscribe
              </motion.button>
            </div>
          </FluidCard>
        </div>
      </section>

      {/* Footer */}
      <footer
        className="py-12"
        style={{ background: 'linear-gradient(180deg, #111 0%, #0a0a0a 100%)' }}
      >
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div
                className="w-8 h-8 rounded-lg flex items-center justify-center"
                style={{ background: theme.gradient }}
              >
                <Workflow size={16} className="text-white" />
              </div>
              <span className="font-bold text-white">FlowAgentLab</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-white/30">
              <Link to="/dashboard" className="hover:text-white transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-white transition-colors">GitHub</a>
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
