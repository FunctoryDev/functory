import { useState, useEffect } from 'react'

const API_BASE = import.meta.env.VITE_FUNCTION_IDEAS_API || '/function-ideas-api'

// Priority colors
const PRIORITY_COLORS = {
  hot: { bg: 'bg-red-50', border: 'border-red-200', text: 'text-red-600', badge: 'bg-red-500' },
  high: { bg: 'bg-orange-50', border: 'border-orange-200', text: 'text-orange-600', badge: 'bg-orange-500' },
  medium: { bg: 'bg-yellow-50', border: 'border-yellow-200', text: 'text-yellow-600', badge: 'bg-yellow-500' },
  low: { bg: 'bg-gray-50', border: 'border-gray-200', text: 'text-gray-600', badge: 'bg-gray-400' }
}

// Main component
export default function FunctionIdeas() {
  const [stats, setStats] = useState(null)
  const [opportunities, setOpportunities] = useState([])
  const [categories, setCategories] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [expandedSlug, setExpandedSlug] = useState(null)

  // Filters
  const [selectedCategory, setSelectedCategory] = useState(null)
  const [selectedPriority, setSelectedPriority] = useState(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState('demand_score')

  useEffect(() => {
    loadData()
  }, [selectedCategory, selectedPriority, sortBy])

  const loadData = async () => {
    try {
      setLoading(true)
      setError(null)

      // Build params
      const params = new URLSearchParams()
      if (selectedCategory) params.append('category', selectedCategory)
      if (selectedPriority) params.append('priority', selectedPriority)
      params.append('sort', sortBy)
      params.append('limit', '50')

      console.log('Fetching from:', API_BASE)

      const [statsRes, oppsRes, catsRes] = await Promise.all([
        fetch(`${API_BASE}/stats`).then(r => {
          if (!r.ok) throw new Error(`Stats API error: ${r.status}`)
          return r.json()
        }),
        fetch(`${API_BASE}/opportunities?${params}`).then(r => {
          if (!r.ok) throw new Error(`Opportunities API error: ${r.status}`)
          return r.json()
        }),
        fetch(`${API_BASE}/categories`).then(r => {
          if (!r.ok) throw new Error(`Categories API error: ${r.status}`)
          return r.json()
        })
      ])

      console.log('Data loaded:', { stats: statsRes, opportunities: oppsRes, categories: catsRes })

      setStats(statsRes)
      setOpportunities(oppsRes.items || [])
      setCategories(catsRes || [])
    } catch (err) {
      console.error('Failed to load data:', err)
      setError(err.message || 'Failed to load data')
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = async () => {
    if (!searchQuery.trim()) {
      loadData()
      return
    }

    try {
      setLoading(true)
      const res = await fetch(`${API_BASE}/opportunities?q=${encodeURIComponent(searchQuery)}&limit=50`)
      const data = await res.json()
      setOpportunities(data.items || [])
    } catch (error) {
      console.error('Search failed:', error)
    } finally {
      setLoading(false)
    }
  }

  const toggleExpand = (slug) => {
    setExpandedSlug(expandedSlug === slug ? null : slug)
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-white to-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-100 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center">
                <span className="text-white text-xl">✨</span>
              </div>
              <div>
                <h1 className="text-xl font-bold text-gray-900">Function Ideas</h1>
                <p className="text-sm text-gray-500">Most wanted GPU/HPC functions</p>
              </div>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Error display */}
        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-xl">
            <div className="flex items-center gap-3">
              <span className="text-red-500 text-xl">⚠️</span>
              <div>
                <h3 className="font-medium text-red-800">Error loading data</h3>
                <p className="text-sm text-red-600">{error}</p>
                <p className="text-xs text-red-500 mt-1">API: {API_BASE}</p>
              </div>
              <button
                onClick={loadData}
                className="ml-auto px-3 py-1 bg-red-100 hover:bg-red-200 text-red-700 rounded-lg text-sm font-medium"
              >
                Retry
              </button>
            </div>
          </div>
        )}

        {/* Stats */}
        {stats && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
            <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
              <p className="text-sm font-medium text-gray-500 mb-1">Total Opportunities</p>
              <p className="text-3xl font-bold text-gray-900">{stats.total_opportunities}</p>
              <p className="text-xs text-gray-400 mt-1">Discovered from GitHub</p>
            </div>
            <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
              <p className="text-sm font-medium text-gray-500 mb-1">🔥 Hot Functions</p>
              <p className="text-3xl font-bold text-gray-900">{stats.hot_opportunities}</p>
              <p className="text-xs text-gray-400 mt-1">Very high demand</p>
            </div>
            <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
              <p className="text-sm font-medium text-gray-500 mb-1">⚡ High Priority</p>
              <p className="text-3xl font-bold text-gray-900">{stats.high_priority}</p>
              <p className="text-xs text-gray-400 mt-1">Strong interest</p>
            </div>
            <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
              <p className="text-sm font-medium text-gray-500 mb-1">⭐ GitHub Stars</p>
              <p className="text-3xl font-bold text-gray-900">{stats.total_github_stars?.toLocaleString()}</p>
              <p className="text-xs text-gray-400 mt-1">Combined reach</p>
            </div>
          </div>
        )}

        {/* Filters */}
        <div className="mb-6 space-y-4">
          {/* Search */}
          <div className="flex gap-4">
            <div className="flex-1 relative">
              <input
                type="text"
                placeholder="🔍 Search functions..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                className="w-full px-4 py-3 bg-white border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-black/10 focus:border-black transition-all"
              />
            </div>
            <button
              onClick={handleSearch}
              className="px-6 py-3 bg-black text-white rounded-xl font-medium hover:bg-gray-800 transition-colors"
            >
              Search
            </button>
          </div>

          {/* Category filters */}
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setSelectedCategory(null)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-all ${
                !selectedCategory
                  ? 'bg-black text-white shadow-lg'
                  : 'bg-white text-gray-600 hover:bg-gray-100 border border-gray-200'
              }`}
            >
              All Categories
            </button>
            {categories.slice(0, 8).map((cat) => (
              <button
                key={cat.key}
                onClick={() => setSelectedCategory(cat.key)}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-all ${
                  selectedCategory === cat.key
                    ? 'bg-black text-white shadow-lg'
                    : 'bg-white text-gray-600 hover:bg-gray-100 border border-gray-200'
                }`}
              >
                {cat.name}
              </button>
            ))}
          </div>

          {/* Priority & Sort */}
          <div className="flex items-center gap-4">
            <select
              value={selectedPriority || ''}
              onChange={(e) => setSelectedPriority(e.target.value || null)}
              className="px-4 py-2 bg-white border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-black/10"
            >
              <option value="">All Priorities</option>
              <option value="hot">Hot</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="px-4 py-2 bg-white border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-black/10"
            >
              <option value="demand_score">Sort by Demand</option>
              <option value="stars">Sort by Stars</option>
              <option value="issues">Sort by Issues</option>
              <option value="recent">Sort by Recent</option>
            </select>
          </div>
        </div>

        {/* Opportunities list */}
        {loading ? (
          <div className="flex items-center justify-center h-64">
            <div className="animate-spin text-4xl">⏳</div>
          </div>
        ) : opportunities.length === 0 ? (
          <div className="text-center py-16">
            <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-gray-100 flex items-center justify-center">
              <span className="text-3xl">🔍</span>
            </div>
            <h3 className="text-lg font-semibold text-gray-700 mb-2">No opportunities found</h3>
            <p className="text-gray-500">Try a different search or scan GitHub for new ideas</p>
          </div>
        ) : (
          <div className="space-y-4">
            {opportunities.map((opp) => {
              const colors = PRIORITY_COLORS[opp.priority_level] || PRIORITY_COLORS.low
              const isExpanded = expandedSlug === opp.slug

              return (
                <div
                  key={opp.slug}
                  className={`bg-white rounded-2xl border ${colors.border} overflow-hidden shadow-sm hover:shadow-md transition-all duration-300`}
                >
                  {/* Main content */}
                  <div
                    className="p-6 cursor-pointer"
                    onClick={() => toggleExpand(opp.slug)}
                  >
                    <div className="flex items-start gap-4">
                      {/* Category icon */}
                      <div className={`w-12 h-12 rounded-xl ${colors.bg} flex items-center justify-center shrink-0`}>
                        <span className="text-2xl">
                          {opp.category === 'image_generation' ? '🖼️' :
                           opp.category === 'video_generation' ? '🎬' :
                           opp.category === 'llm_inference' ? '🧠' :
                           opp.category === 'speech_synthesis' ? '🎵' :
                           opp.category === 'computer_vision' ? '👁️' :
                           opp.category === '3d_generation' ? '📦' :
                           opp.category === 'document_ai' ? '📄' :
                           opp.category === 'image_editing' ? '🎨' :
                           opp.category === 'code_ai' ? '💻' :
                           opp.category === 'data_processing' ? '🗄️' :
                           opp.category === 'multimodal' ? '✨' : '🔧'}
                        </span>
                      </div>

                      {/* Content */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-2 flex-wrap">
                          <h3 className="text-lg font-semibold text-gray-900 truncate">
                            {opp.title}
                          </h3>
                          <span className={`px-2 py-0.5 rounded-full text-xs font-medium text-white ${colors.badge}`}>
                            {opp.priority_label}
                          </span>
                          {opp.gpu_intensive && (
                            <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-700">
                              GPU
                            </span>
                          )}
                        </div>

                        <p className="text-sm text-gray-500 line-clamp-2 mb-3">
                          {opp.description}
                        </p>

                        {/* Metrics */}
                        <div className="flex items-center gap-4 text-sm">
                          <div className="flex items-center gap-1 text-gray-500">
                            <span>🔥</span>
                            <span className="font-medium">{Math.round(opp.demand_score)}</span>
                            <span className="text-gray-400">score</span>
                          </div>
                          <div className="flex items-center gap-1 text-gray-500">
                            <span>⭐</span>
                            <span>{opp.github_stars_total?.toLocaleString()}</span>
                          </div>
                          <div className="flex items-center gap-1 text-gray-500">
                            <span>💬</span>
                            <span>{opp.github_issues_count}</span>
                          </div>
                          <div className="flex items-center gap-1 text-gray-500">
                            <span>⚠️</span>
                            <span>{opp.api_request_mentions}</span>
                          </div>
                        </div>
                      </div>

                      {/* Expand toggle */}
                      <div className="p-2 hover:bg-gray-100 rounded-lg">
                        <span className="text-gray-400">{isExpanded ? '▲' : '▼'}</span>
                      </div>
                    </div>
                  </div>

                  {/* Expanded content */}
                  {isExpanded && (
                    <div className="px-6 pb-6 pt-2 border-t border-gray-100">
                      {/* Keywords */}
                      {opp.keywords?.length > 0 && (
                        <div className="mb-4">
                          <h4 className="text-sm font-medium text-gray-700 mb-2">Keywords</h4>
                          <div className="flex flex-wrap gap-2">
                            {opp.keywords.slice(0, 10).map((kw, i) => (
                              <span key={i} className="px-2 py-1 bg-gray-100 rounded-lg text-xs text-gray-600">
                                {kw}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Sample requests */}
                      {opp.sample_requests?.length > 0 && (
                        <div className="mb-4">
                          <h4 className="text-sm font-medium text-gray-700 mb-2">User Requests</h4>
                          <div className="space-y-2">
                            {opp.sample_requests.slice(0, 3).map((req, i) => {
                              // Handle both old string format and new object format
                              const text = typeof req === 'string' ? req : req.text
                              const username = typeof req === 'object' ? req.username : null
                              const date = typeof req === 'object' ? req.date : null
                              const url = typeof req === 'object' ? req.url : null

                              return (
                                <div key={i} className="p-3 bg-blue-50 rounded-lg">
                                  <div className="flex items-start justify-between gap-2">
                                    <p className="text-sm text-blue-800 italic flex-1">"{text}"</p>
                                    {url && (
                                      <a
                                        href={url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="shrink-0 p-1.5 bg-blue-100 hover:bg-blue-200 rounded-lg text-blue-600 hover:text-blue-800 transition-colors"
                                        title="Voir sur GitHub"
                                      >
                                        🔗
                                      </a>
                                    )}
                                  </div>
                                  {(username || date) && (
                                    <div className="flex items-center justify-between text-xs mt-2">
                                      {username && (
                                        <a
                                          href={`https://github.com/${username}`}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="flex items-center gap-1 text-gray-600 hover:text-blue-600 transition-colors"
                                        >
                                          <span>👤</span>
                                          <span className="font-medium">@{username}</span>
                                          <span className="text-gray-400">↗</span>
                                        </a>
                                      )}
                                      {date && (
                                        <span className="text-gray-500">
                                          📅 {new Date(date).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })}
                                        </span>
                                      )}
                                    </div>
                                  )}
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      )}

                      {/* Source repos */}
                      {opp.source_repos?.length > 0 && (
                        <div className="mb-4">
                          <h4 className="text-sm font-medium text-gray-700 mb-2">Related Repositories</h4>
                          <div className="space-y-2">
                            {opp.source_repos.slice(0, 5).map((repo, i) => (
                              <a
                                key={i}
                                href={repo.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors group"
                              >
                                <div className="flex items-center gap-2">
                                  <span>🔗</span>
                                  <span className="text-sm font-medium text-gray-700 group-hover:text-gray-900">
                                    {repo.name}
                                  </span>
                                </div>
                                <div className="flex items-center gap-1 text-yellow-500">
                                  <span>⭐</span>
                                  <span className="text-sm">{repo.stars?.toLocaleString()}</span>
                                </div>
                              </a>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Typical use cases */}
                      {opp.typical_use_cases?.length > 0 && (
                        <div>
                          <h4 className="text-sm font-medium text-gray-700 mb-2">Typical Use Cases</h4>
                          <div className="flex flex-wrap gap-2">
                            {opp.typical_use_cases.map((uc, i) => (
                              <span key={i} className="px-3 py-1 bg-green-50 rounded-lg text-xs text-green-700 font-medium">
                                {uc}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        {/* Category breakdown */}
        {stats?.categories && stats.categories.length > 0 && (
          <div className="mt-12 bg-white rounded-2xl p-6 border border-gray-100 shadow-sm">
            <h2 className="text-xl font-bold text-gray-900 mb-6">Category Breakdown</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {stats.categories.map((cat) => (
                <div
                  key={cat.category}
                  onClick={() => setSelectedCategory(cat.category)}
                  className="p-4 rounded-xl bg-gray-50 hover:bg-gray-100 transition-all cursor-pointer"
                >
                  <div className="flex items-center gap-3 mb-3">
                    <div className="w-10 h-10 rounded-lg bg-white flex items-center justify-center shadow-sm">
                      <span className="text-xl">
                        {cat.category === 'image_generation' ? '🖼️' :
                         cat.category === 'video_generation' ? '🎬' :
                         cat.category === 'llm_inference' ? '🧠' :
                         cat.category === 'speech_synthesis' ? '🎵' :
                         cat.category === 'computer_vision' ? '👁️' :
                         cat.category === '3d_generation' ? '📦' :
                         cat.category === 'document_ai' ? '📄' :
                         cat.category === 'image_editing' ? '🎨' :
                         cat.category === 'code_ai' ? '💻' :
                         cat.category === 'data_processing' ? '🗄️' :
                         cat.category === 'multimodal' ? '✨' : '🔧'}
                      </span>
                    </div>
                    <div>
                      <h3 className="font-semibold text-gray-900">{cat.name}</h3>
                      <p className="text-xs text-gray-500">{cat.count} opportunities</p>
                    </div>
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-gray-500">Avg Score</span>
                    <span className="font-medium text-gray-900">{cat.avg_score}</span>
                  </div>
                  <div className="flex items-center justify-between text-sm mt-1">
                    <span className="text-gray-500">Total Stars</span>
                    <span className="font-medium text-gray-900">{cat.total_stars?.toLocaleString()}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* CTA */}
        <div className="mt-12 bg-gradient-to-br from-purple-600 to-pink-600 rounded-2xl p-8 text-center text-white">
          <h2 className="text-2xl font-bold mb-3">Want to Build One of These?</h2>
          <p className="text-purple-100 mb-6 max-w-2xl mx-auto">
            These are the most requested functions on GitHub. Build them on Functory
            and monetize your compute-intensive code.
          </p>
          <a
            href="https://functory.dev"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 px-6 py-3 bg-white text-purple-600 rounded-xl font-semibold hover:bg-purple-50 transition-colors"
          >
            ✨ Start Building on Functory →
          </a>
        </div>
      </main>

      {/* Footer */}
      <footer className="bg-white border-t border-gray-100 mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex items-center justify-between">
            <p className="text-sm text-gray-500">
              Data sourced from GitHub repos, issues, and discussions
            </p>
            <p className="text-sm text-gray-500">
              Updated: {stats?.last_scan ? new Date(stats.last_scan).toLocaleDateString() : 'Never'}
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}
