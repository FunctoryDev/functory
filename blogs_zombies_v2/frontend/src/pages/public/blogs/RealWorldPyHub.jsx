import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform, useInView } from 'framer-motion'
import {
  ArrowRight, Calendar, Clock, Code, Terminal, Package,
  Server, FileCode, ChevronRight, BookOpen, Cpu
} from 'lucide-react'
import { blogApi } from '../../../utils/api'

const EASE_OUT = [0.16, 1, 0.3, 1]

// RealWorldPyHub Design System - Clean Educational 2025
const theme = {
  python: '#4D8BEA',
  lightBlue: '#D9E6FF',
  gray: '#F4F4F6',
  dark: '#111111',
  white: '#FFFFFF',
}

// Project Cards Illustration
function ProjectCardsIllustration() {
  const projects = [
    { icon: Server, label: 'API' },
    { icon: Terminal, label: 'CLI' },
    { icon: Cpu, label: 'Auto' },
    { icon: FileCode, label: 'Scrape' },
  ]

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.8, delay: 0.5 }}
      className="flex items-center justify-center gap-4"
    >
      {projects.map((project, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 20, rotate: -5 + i * 3 }}
          animate={{ opacity: 1, y: 0, rotate: -5 + i * 3 }}
          transition={{ delay: 0.6 + i * 0.1, duration: 0.5 }}
          whileHover={{ y: -10, rotate: 0, transition: { duration: 0.2 } }}
          className="w-20 h-24 rounded-xl bg-white shadow-lg border border-[#D9E6FF] flex flex-col items-center justify-center gap-2 cursor-pointer"
        >
          <project.icon size={24} className="text-[#4D8BEA]" strokeWidth={1.5} />
          <span className="text-xs font-medium text-[#111]/60">{project.label}</span>
        </motion.div>
      ))}
    </motion.div>
  )
}

// Clean Card Component
function CleanCard({ children, className = "", delay = 0 }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-10%" })

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT }}
      className={`bg-white rounded-2xl border border-[#E8E8E8] shadow-[0_4px_20px_rgba(0,0,0,0.03)] ${className}`}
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
          whileHover={{ y: -6, transition: { duration: 0.2 } }}
          className="group bg-white rounded-2xl border border-[#E8E8E8] overflow-hidden hover:border-[#4D8BEA]/30 hover:shadow-[0_16px_40px_rgba(77,139,234,0.1)] transition-all duration-300"
        >
          {/* Blue accent */}
          <div className="h-1 bg-[#4D8BEA]" />

          <div className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <span className="px-3 py-1 text-xs font-semibold rounded-full bg-[#4D8BEA]/10 text-[#4D8BEA]">
                Python
              </span>
              <span className="px-3 py-1 text-xs font-semibold rounded-full bg-[#F4F4F6] text-[#111]/50">
                Project
              </span>
            </div>

            <h3 className="text-lg font-bold text-[#111] mb-3 line-clamp-2 group-hover:text-[#4D8BEA] transition-colors" style={{ fontFamily: "'Inter', sans-serif" }}>
              {article.title}
            </h3>

            <p className="text-[#111]/50 text-sm leading-relaxed mb-4 line-clamp-2">
              {article.meta_description || 'Learn Python through practical projects...'}
            </p>

            <div className="flex items-center justify-between pt-4 border-t border-[#F4F4F6]">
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
              <div className="w-8 h-8 rounded-full bg-[#4D8BEA]/10 flex items-center justify-center group-hover:bg-[#4D8BEA] transition-colors">
                <ArrowRight size={14} className="text-[#4D8BEA] group-hover:text-white transition-colors" />
              </div>
            </div>
          </div>
        </motion.article>
      </Link>
    </motion.div>
  )
}

// Project Card
function ProjectCard({ icon: Icon, title, level, delay }) {
  const levelColors = {
    Beginner: 'bg-emerald-100 text-emerald-700',
    Intermediate: 'bg-[#4D8BEA]/10 text-[#4D8BEA]',
    Advanced: 'bg-purple-100 text-purple-700',
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      whileHover={{ y: -4 }}
      className="bg-white rounded-xl p-5 border border-[#E8E8E8] hover:border-[#4D8BEA]/30 hover:shadow-lg transition-all cursor-pointer"
    >
      <div className="flex items-start gap-4">
        <div className="w-10 h-10 rounded-lg bg-[#D9E6FF] flex items-center justify-center shrink-0">
          <Icon size={18} className="text-[#4D8BEA]" strokeWidth={1.5} />
        </div>
        <div className="flex-1 min-w-0">
          <span className={`inline-block px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider rounded-md mb-2 ${levelColors[level]}`}>
            {level}
          </span>
          <h3 className="text-sm font-semibold text-[#111] line-clamp-2" style={{ fontFamily: "'Inter', sans-serif" }}>{title}</h3>
        </div>
      </div>
    </motion.div>
  )
}

// Essential Card
function EssentialCard({ icon: Icon, title, description, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ y: -6 }}
      className="bg-white rounded-2xl p-8 border border-[#E8E8E8] hover:shadow-[0_20px_50px_rgba(77,139,234,0.1)] transition-all cursor-pointer"
    >
      <div className="w-12 h-12 rounded-xl bg-[#D9E6FF] flex items-center justify-center mb-5">
        <Icon size={24} className="text-[#4D8BEA]" strokeWidth={1.5} />
      </div>
      <h3 className="text-xl font-bold text-[#111] mb-3" style={{ fontFamily: "'Inter', sans-serif" }}>{title}</h3>
      <p className="text-sm text-[#111]/50 leading-relaxed">{description}</p>
    </motion.div>
  )
}

// Code Snippet
function CodeSnippet({ code, language, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.4, delay }}
      className="bg-[#FAFAFA] rounded-xl border border-[#E8E8E8] overflow-hidden"
    >
      <div className="flex items-center gap-2 px-4 py-2 border-b border-[#E8E8E8] bg-white">
        <div className="w-3 h-3 rounded-full bg-red-400/50" />
        <div className="w-3 h-3 rounded-full bg-yellow-400/50" />
        <div className="w-3 h-3 rounded-full bg-green-400/50" />
        <span className="ml-2 text-xs text-[#111]/30 font-mono">{language}</span>
      </div>
      <pre className="p-4 text-sm overflow-x-auto">
        <code className="text-[#111]/80 font-mono">{code}</code>
      </pre>
    </motion.div>
  )
}

export default function RealWorldPyHub() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const heroRef = useRef(null)
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] })
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 80])
  const heroOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  useEffect(() => {
    loadArticles()
  }, [])

  const loadArticles = async () => {
    try {
      const res = await blogApi.getArticles('realworldpyhub.com', { limit: 6 })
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
      <section ref={heroRef} className="relative min-h-[85vh] flex items-center justify-center overflow-hidden bg-[#F4F4F6]">
        {/* Subtle background pattern */}
        <div
          className="absolute inset-0 opacity-30"
          style={{
            backgroundImage: `radial-gradient(circle at 1px 1px, #4D8BEA15 1px, transparent 0)`,
            backgroundSize: '40px 40px',
          }}
        />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 max-w-4xl mx-auto px-6 text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full mb-8 bg-white shadow-sm border border-[#E8E8E8]"
          >
            <Code size={14} className="text-[#4D8BEA]" />
            <span className="text-sm text-[#111] font-medium">Learn by Building</span>
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-4xl md:text-6xl lg:text-7xl font-bold text-[#111] mb-6 tracking-tight"
          >
            Learn Python by building
            <br />
            <span className="text-[#4D8BEA]">real things.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="text-lg text-[#111]/50 max-w-md mx-auto mb-10"
          >
            Practical Python projects from APIs to automation pipelines.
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
              className="inline-flex items-center gap-2 px-8 py-4 rounded-xl text-white font-semibold bg-[#4D8BEA] shadow-[0_15px_40px_-10px_rgba(77,139,234,0.4)]"
            >
              Browse Projects
              <ArrowRight size={18} />
            </motion.a>
          </motion.div>

          {/* Project Cards Illustration */}
          <div className="mt-16">
            <ProjectCardsIllustration />
          </div>
        </motion.div>
      </section>

      {/* Project Library */}
      <section id="projects" className="py-24">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#111] mb-3">Project Library</h2>
            <p className="text-[#111]/50">Hands-on projects for every skill level</p>
          </motion.div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <ProjectCard icon={Server} title="Build a FastAPI microservice" level="Intermediate" delay={0.1} />
            <ProjectCard icon={Terminal} title="Create a CLI tool in 20 lines" level="Beginner" delay={0.12} />
            <ProjectCard icon={Cpu} title="Automate a dataset pipeline" level="Intermediate" delay={0.14} />
            <ProjectCard icon={FileCode} title="Web scraper with BeautifulSoup" level="Beginner" delay={0.16} />
            <ProjectCard icon={Package} title="Build a Python package" level="Advanced" delay={0.18} />
            <ProjectCard icon={BookOpen} title="REST API testing framework" level="Intermediate" delay={0.2} />
          </div>
        </div>
      </section>

      {/* Python Essentials */}
      <section className="py-24 bg-[#F4F4F6]">
        <div className="max-w-5xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#111] mb-3">Python Essentials</h2>
            <p className="text-[#111]/50">Modern Python concepts explained</p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <EssentialCard
              icon={Cpu}
              title="Async IO"
              description="Master asynchronous programming with asyncio and aiohttp for high-performance applications."
              delay={0.1}
            />
            <EssentialCard
              icon={Code}
              title="Type Hints"
              description="Write safer, more maintainable code with Python's type annotation system."
              delay={0.15}
            />
            <EssentialCard
              icon={Package}
              title="Modern Packaging"
              description="Learn pyproject.toml, Poetry, and modern Python project structure."
              delay={0.2}
            />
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
              <h2 className="text-3xl font-bold text-[#111] mb-2">Latest Tutorials</h2>
              <p className="text-[#111]/50">Step-by-step Python guides</p>
            </div>
            <Link to="/dashboard" className="text-[#4D8BEA] text-sm font-medium flex items-center gap-1 hover:gap-2 transition-all">
              View all <ChevronRight size={16} />
            </Link>
          </motion.div>

          {loading ? (
            <div className="flex justify-center py-20">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="w-8 h-8 border-2 border-[#4D8BEA] border-t-transparent rounded-full"
              />
            </div>
          ) : articles.length === 0 ? (
            <CleanCard className="p-16 text-center">
              <Code size={48} className="mx-auto mb-4 text-[#111]/20" strokeWidth={1} />
              <h3 className="text-xl font-bold text-[#111] mb-2">No tutorials yet</h3>
              <p className="text-[#111]/50">Python content coming soon...</p>
            </CleanCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {articles.map((article, index) => (
                <ArticleCard key={article.slug || article.id} article={article} index={index} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Code Snippets */}
      <section className="py-24 bg-[#F4F4F6]">
        <div className="max-w-3xl mx-auto px-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-[#111] mb-3">Code Snippets</h2>
            <p className="text-[#111]/50">Quick patterns you can copy-paste</p>
          </motion.div>

          <div className="space-y-4">
            <CodeSnippet
              language="python"
              code={`async def fetch_all(urls: list[str]) -> list[dict]:
    async with aiohttp.ClientSession() as session:
        tasks = [fetch(session, url) for url in urls]
        return await asyncio.gather(*tasks)`}
              delay={0.1}
            />
            <CodeSnippet
              language="python"
              code={`from functools import lru_cache

@lru_cache(maxsize=128)
def fibonacci(n: int) -> int:
    if n < 2: return n
    return fibonacci(n - 1) + fibonacci(n - 2)`}
              delay={0.15}
            />
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 bg-white border-t border-[#E8E8E8]">
        <div className="max-w-5xl mx-auto px-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-[#4D8BEA] flex items-center justify-center">
                <Code size={16} className="text-white" />
              </div>
              <span className="font-bold text-[#111]">RealWorldPyHub</span>
            </div>
            <div className="flex items-center gap-6 text-sm text-[#111]/40">
              <Link to="/dashboard" className="hover:text-[#4D8BEA] transition-colors">Dashboard</Link>
              <a href="#" className="hover:text-[#4D8BEA] transition-colors">GitHub</a>
              <a href="#" className="hover:text-[#4D8BEA] transition-colors">Discord</a>
            </div>
          </div>
          <div className="mt-8 pt-8 border-t border-[#E8E8E8] text-center">
            <p className="text-xs text-[#111]/30">Powered by Blogs Zombies v2 — AI Content Generation</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
