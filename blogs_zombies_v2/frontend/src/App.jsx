import { Routes, Route, Navigate } from 'react-router-dom'

// Growth Hub pages
import GrowthDashboard from './pages/growth/GrowthDashboard'
import AutomationsPage from './pages/automations/AutomationsPage'
import BlogsZombiesAutomation from './pages/automations/BlogsZombiesAutomation'
import PipelineMonitor from './pages/automations/PipelineMonitor'
import GithubScoutPage from './pages/automations/GithubScoutPage'
import FunctoryScoutingPage from './pages/automations/FunctoryScoutingPage'
import DataAnalystScoutPage from './pages/automations/DataAnalystScoutPage'

// Original Blogs Zombies pages (now under automations)
import BlogsList from './pages/BlogsList'
import ArticlesList from './pages/ArticlesList'
import ArticleDetail from './pages/ArticleDetail'
import EventsList from './pages/EventsList'

// Public blog pages
import BlogHome from './pages/public/BlogHome'
import BlogArticle from './pages/public/BlogArticle'
import FunctionIdeas from './pages/public/FunctionIdeas'

// Layouts
import DashboardLayout from './components/DashboardLayout'

function App() {
  return (
    <Routes>
      {/* Dashboard routes (admin) */}
      <Route path="/dashboard" element={<DashboardLayout />}>
        {/* Growth Hub main dashboard */}
        <Route index element={<GrowthDashboard />} />

        {/* Automations */}
        <Route path="automations" element={<AutomationsPage />} />
        <Route path="automations/blogs-zombies" element={<BlogsZombiesAutomation />} />
        <Route path="automations/blogs-zombies/pipeline" element={<PipelineMonitor />} />
        <Route path="automations/github-scout" element={<GithubScoutPage />} />
        <Route path="automations/functory-scouting" element={<FunctoryScoutingPage />} />
        <Route path="automations/data-analyst-scout" element={<DataAnalystScoutPage />} />

        {/* Blogs Zombies sub-pages */}
        <Route path="blogs" element={<BlogsList />} />
        <Route path="articles" element={<ArticlesList />} />
        <Route path="articles/:id" element={<ArticleDetail />} />
        <Route path="events" element={<EventsList />} />
      </Route>

      {/* Public blog routes */}
      <Route path="/blog/:domain" element={<BlogHome />} />
      <Route path="/blog/:domain/:slug" element={<BlogArticle />} />

      {/* Function Ideas - Public page */}
      <Route path="/function-ideas" element={<FunctionIdeas />} />

      {/* Default redirect */}
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}

export default App
