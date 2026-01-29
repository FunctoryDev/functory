import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || '/api'
const API_TOKEN = import.meta.env.VITE_API_TOKEN || 'A8Ov5EP15xLa2umjY5qcyszvfgbQX48XszHskYjjJxImT1ggKhysyCbAgQZA0s'

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${API_TOKEN}`,
  },
})

// Public API (no auth)
const publicApi = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Dashboard API functions
export const dashboardApi = {
  // Stats
  getStats: () => api.get('/stats'),

  // Blogs
  getBlogs: () => api.get('/blogs'),
  getBlog: (domain) => api.get(`/blogs/${domain}`),
  getEditorialContext: (domain) => api.get(`/blogs/${domain}/editorial-context`),

  // Events
  getEvents: (params) => api.get('/events', { params }),
  getEvent: (id) => api.get(`/events/${id}`),

  // Articles
  getArticles: (params) => api.get('/articles', { params }),
  getArticle: (id) => api.get(`/articles/${id}`),
  publishArticle: (id, data) => api.post(`/articles/${id}/publish`, data),
  deleteArticle: (id) => api.delete(`/articles/${id}`),

  // Pipeline
  triggerScrape: (source) => api.post('/pipeline/scrape', null, { params: { source } }),
  classifyEvent: (eventId) => api.post(`/pipeline/classify/${eventId}`),
  generateArticle: (classificationId) => api.post(`/pipeline/generate/${classificationId}`),

  // Pipeline Logs & Monitoring
  getPipelineStatus: () => api.get('/pipeline/status'),
  getPipelineLogs: (params) => api.get('/pipeline/logs', { params }),
  addPipelineLog: (log) => api.post('/pipeline/logs', log),
  clearPipelineLogs: () => api.delete('/pipeline/logs'),
  getPipelineExecutions: (params) => api.get('/pipeline/executions', { params }),
  createPipelineExecution: () => api.post('/pipeline/executions'),
  updatePipelineExecution: (executionId, data) => api.patch(`/pipeline/executions/${executionId}`, null, { params: data }),
}

// Public blog API functions
export const blogApi = {
  getArticles: (domain, params) => publicApi.get(`/public/blogs/${domain}/articles`, { params }),
  getArticle: (domain, slug) => publicApi.get(`/public/blogs/${domain}/articles/${slug}`),
}

// GitHub Scout API functions
export const githubScoutApi = {
  getStats: () => api.get('/github-scout/stats'),
  getRepos: (params) => api.get('/github-scout/repos', { params }),
  getRepo: (fullName) => api.get(`/github-scout/repos/${fullName}`),
  fetchTrending: (params) => api.post('/github-scout/fetch', null, { params }),
  getLanguages: () => api.get('/github-scout/languages'),
  getDomainTags: () => api.get('/github-scout/domain-tags'),
  getCategories: () => api.get('/github-scout/categories'),
}

// Functory Scouting API functions
export const functoryScoutingApi = {
  // Stats
  getStats: () => api.get('/functory-scouting/stats'),

  // Prospects
  getProspects: (params) => api.get('/functory-scouting/prospects', { params }),
  getProspect: (username) => api.get(`/functory-scouting/prospects/${username}`),
  updateProspectStatus: (username, status, notes) =>
    api.put(`/functory-scouting/prospects/${username}/status`, null, { params: { status, notes } }),

  // Repos
  getRepos: (params) => api.get('/functory-scouting/repos', { params }),
  getRepo: (fullName) => api.get(`/functory-scouting/repos/${encodeURIComponent(fullName)}`),

  // Scanning
  triggerScan: (queries, deep = true) =>
    api.post('/functory-scouting/scan', null, { params: { queries, deep } }),
  scanRepo: (fullName) =>
    api.post(`/functory-scouting/scan/repo/${encodeURIComponent(fullName)}`),
  scanUser: (username, limit = 10) =>
    api.post(`/functory-scouting/scan/user/${username}`, null, { params: { limit } }),

  // Config & Metadata
  getProfiles: () => api.get('/functory-scouting/profiles'),
  getScoreCategories: () => api.get('/functory-scouting/score-categories'),
  getQueries: () => api.get('/functory-scouting/queries'),
  getScanLogs: (limit = 20) => api.get('/functory-scouting/scan-logs', { params: { limit } }),

  // Outreach
  getOutreachTemplates: () => api.get('/functory-scouting/outreach-templates'),
  logOutreach: (data) => api.post('/functory-scouting/outreach', null, { params: data }),
  updateOutreachResponse: (logId, outcome, responseContent) =>
    api.put(`/functory-scouting/outreach/${logId}/response`, null, { params: { outcome, response_content: responseContent } }),
}

// Function Ideas Scanner API
const FUNCTION_IDEAS_API = import.meta.env.VITE_FUNCTION_IDEAS_API || '/function-ideas-api'

const functionIdeasApi = axios.create({
  baseURL: FUNCTION_IDEAS_API,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Data Analyst Scout API functions
export const dataAnalystScoutApi = {
  // Stats
  getStats: () => api.get('/data-analyst-scout/stats'),

  // Repos
  getRepos: (params) => api.get('/data-analyst-scout/repos', { params }),
  getRepo: (fullName) => api.get(`/data-analyst-scout/repos/${encodeURIComponent(fullName)}`),

  // Metadata
  getCategories: () => api.get('/data-analyst-scout/categories'),
  getLanguages: () => api.get('/data-analyst-scout/languages'),
  getDataTools: () => api.get('/data-analyst-scout/data-tools'),
  getQueries: () => api.get('/data-analyst-scout/queries'),
  getScanLogs: (limit = 20) => api.get('/data-analyst-scout/scan-logs', { params: { limit } }),

  // Scanning
  triggerScan: (params) => api.post('/data-analyst-scout/scan', null, { params }),
  scanRepo: (fullName) => api.post(`/data-analyst-scout/scan/repo/${encodeURIComponent(fullName)}`),
}

export const functionIdeasScannerApi = {
  // Stats
  getStats: () => functionIdeasApi.get('/stats'),

  // Opportunities
  getOpportunities: (params) => functionIdeasApi.get('/opportunities', { params }),
  getOpportunity: (slug) => functionIdeasApi.get(`/opportunities/${slug}`),
  getHotOpportunities: () => functionIdeasApi.get('/opportunities/hot'),
  getTopOpportunities: (limit = 10) => functionIdeasApi.get('/opportunities/top', { params: { limit } }),

  // Categories
  getCategories: () => functionIdeasApi.get('/categories'),

  // Scanning
  triggerScan: (category) => functionIdeasApi.post('/scan', null, { params: { category } }),
  triggerSyncScan: (category) => functionIdeasApi.post('/scan/sync', null, { params: { category } }),
  deepScan: (slug) => functionIdeasApi.post(`/opportunities/${slug}/deep-scan`),
}

export default api
