import { useState, useEffect } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ChevronLeft, Calendar, Clock, FileText, CheckCircle,
  RefreshCw, Trash2, Send, Eye, AlertCircle, X
} from 'lucide-react'
import { dashboardApi } from '../utils/api'

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1]

const statusConfig = {
  published: { label: 'Published', class: 'badge-green', icon: CheckCircle },
  validated: { label: 'Validated', class: 'badge-blue', icon: Eye },
  draft: { label: 'Draft', class: 'badge-gray', icon: FileText },
  generating: { label: 'Generating', class: 'badge-yellow', icon: Clock },
  failed: { label: 'Failed', class: 'badge-red', icon: X },
}

function ConfirmModal({ isOpen, onClose, onConfirm, title, message, confirmText, danger = false }) {
  return (
    <AnimatePresence>
      {isOpen && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 20 }}
            className="fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-md bg-white rounded-3xl p-8 z-50 shadow-2xl"
          >
            <h3 className="text-2xl font-bold text-black mb-2">{title}</h3>
            <p className="text-neutral-500 mb-6">{message}</p>
            <div className="flex gap-3">
              <button
                onClick={onClose}
                className="flex-1 btn btn-secondary"
              >
                Cancel
              </button>
              <button
                onClick={onConfirm}
                className={`flex-1 btn ${danger ? 'btn-danger' : 'btn-primary'}`}
              >
                {confirmText}
              </button>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  )
}

export default function ArticleDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [article, setArticle] = useState(null)
  const [loading, setLoading] = useState(true)
  const [publishing, setPublishing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [showDeleteModal, setShowDeleteModal] = useState(false)
  const [showPublishModal, setShowPublishModal] = useState(false)

  useEffect(() => {
    loadArticle()
  }, [id])

  const loadArticle = async () => {
    try {
      const res = await dashboardApi.getArticle(id)
      setArticle(res.data)
    } catch (error) {
      console.error('Failed to load article:', error)
    } finally {
      setLoading(false)
    }
  }

  const handlePublish = async () => {
    setPublishing(true)
    setShowPublishModal(false)
    try {
      await dashboardApi.publishArticle(id)
      await loadArticle()
    } catch (error) {
      alert('Failed to publish: ' + error.message)
    } finally {
      setPublishing(false)
    }
  }

  const handleDelete = async () => {
    setDeleting(true)
    setShowDeleteModal(false)
    try {
      await dashboardApi.deleteArticle(id)
      navigate('/dashboard/articles')
    } catch (error) {
      alert('Failed to delete: ' + error.message)
      setDeleting(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
        >
          <RefreshCw size={32} className="text-neutral-300" />
        </motion.div>
      </div>
    )
  }

  if (!article) {
    return (
      <div className="text-center py-20">
        <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center">
          <AlertCircle size={28} className="text-neutral-300" />
        </div>
        <h2 className="text-2xl font-bold text-black mb-2">Article Not Found</h2>
        <p className="text-neutral-500 mb-6">The article you're looking for doesn't exist.</p>
        <Link to="/dashboard/articles">
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="btn btn-primary"
          >
            <ChevronLeft size={18} />
            Back to Articles
          </motion.button>
        </Link>
      </div>
    )
  }

  const status = statusConfig[article.status] || statusConfig.draft

  return (
    <div className="space-y-8">
      {/* Back button */}
      <motion.div
        initial={{ opacity: 0, x: -20 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
      >
        <Link to="/dashboard/articles">
          <motion.button
            whileHover={{ x: -4 }}
            className="flex items-center gap-2 text-neutral-500 hover:text-black transition-colors"
          >
            <ChevronLeft size={18} />
            <span className="text-sm font-medium">Back to Articles</span>
          </motion.button>
        </Link>
      </motion.div>

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        className="flex flex-col lg:flex-row lg:items-start justify-between gap-6"
      >
        <div className="flex-1">
          <div className="flex items-center gap-3 mb-4">
            <span className={`badge ${status.class}`}>
              <status.icon size={12} className="mr-1" />
              {status.label}
            </span>
            <span className="badge badge-gray">{article.blog_domain}</span>
          </div>
          <h1 className="text-3xl md:text-4xl font-bold text-black tracking-tight leading-tight">
            {article.title}
          </h1>
          {article.meta_description && (
            <p className="text-neutral-500 mt-4 text-lg leading-relaxed">
              {article.meta_description}
            </p>
          )}
        </div>

        {/* Actions */}
        <div className="flex items-center gap-3 shrink-0">
          {article.status !== 'published' && (
            <motion.button
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setShowPublishModal(true)}
              disabled={publishing}
              className="btn btn-primary"
            >
              {publishing ? (
                <>
                  <RefreshCw size={18} className="animate-spin" />
                  Publishing...
                </>
              ) : (
                <>
                  <Send size={18} />
                  Publish
                </>
              )}
            </motion.button>
          )}
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setShowDeleteModal(true)}
            disabled={deleting}
            className="btn btn-secondary text-red-600 hover:bg-red-50"
          >
            <Trash2 size={18} />
          </motion.button>
        </div>
      </motion.div>

      {/* Metadata */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.1, ease: EASE_OUT_EXPO }}
        className="grid grid-cols-2 md:grid-cols-4 gap-4"
      >
        <div className="card p-4">
          <div className="flex items-center gap-2 text-neutral-400 mb-1">
            <Calendar size={14} />
            <span className="text-xs font-medium uppercase tracking-wider">Created</span>
          </div>
          <p className="font-semibold text-black">
            {new Date(article.created_at).toLocaleDateString()}
          </p>
        </div>
        {article.published_at && (
          <div className="card p-4">
            <div className="flex items-center gap-2 text-neutral-400 mb-1">
              <CheckCircle size={14} />
              <span className="text-xs font-medium uppercase tracking-wider">Published</span>
            </div>
            <p className="font-semibold text-black">
              {new Date(article.published_at).toLocaleDateString()}
            </p>
          </div>
        )}
        <div className="card p-4">
          <div className="flex items-center gap-2 text-neutral-400 mb-1">
            <FileText size={14} />
            <span className="text-xs font-medium uppercase tracking-wider">Words</span>
          </div>
          <p className="font-semibold text-black">{article.word_count || 0}</p>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-2 text-neutral-400 mb-1">
            <Clock size={14} />
            <span className="text-xs font-medium uppercase tracking-wider">Read Time</span>
          </div>
          <p className="font-semibold text-black">{article.reading_time || '~5'} min</p>
        </div>
      </motion.div>

      {/* Validation */}
      {article.validation && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
          className="card p-6"
        >
          <h3 className="font-semibold text-lg text-black mb-4">Validation Results</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className={`p-4 rounded-2xl ${article.validation.seo_score >= 60 ? 'bg-emerald-50' : 'bg-red-50'}`}>
              <p className="text-xs font-medium text-neutral-500 uppercase mb-1">SEO Score</p>
              <p className={`text-2xl font-bold ${article.validation.seo_score >= 60 ? 'text-emerald-600' : 'text-red-600'}`}>
                {article.validation.seo_score}%
              </p>
            </div>
            <div className={`p-4 rounded-2xl ${article.validation.content_quality_score >= 60 ? 'bg-emerald-50' : 'bg-amber-50'}`}>
              <p className="text-xs font-medium text-neutral-500 uppercase mb-1">Content</p>
              <p className="text-2xl font-bold text-emerald-600">
                {article.validation.content_quality_score}%
              </p>
            </div>
            <div className={`p-4 rounded-2xl ${article.validation.has_cta ? 'bg-emerald-50' : 'bg-red-50'}`}>
              <p className="text-xs font-medium text-neutral-500 uppercase mb-1">CTA</p>
              <p className={`text-2xl font-bold ${article.validation.has_cta ? 'text-emerald-600' : 'text-red-600'}`}>
                {article.validation.has_cta ? 'Yes' : 'No'}
              </p>
            </div>
            <div className="p-4 rounded-2xl bg-neutral-100">
              <p className="text-xs font-medium text-neutral-500 uppercase mb-1">Overall</p>
              <p className={`text-2xl font-bold ${article.validation.is_valid ? 'text-emerald-600' : 'text-red-600'}`}>
                {article.validation.is_valid ? 'Valid' : 'Invalid'}
              </p>
            </div>
          </div>
        </motion.div>
      )}

      {/* Content Preview */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.3, ease: EASE_OUT_EXPO }}
        className="card overflow-hidden"
      >
        <div className="p-6 border-b border-neutral-100 flex items-center justify-between">
          <h3 className="font-semibold text-lg text-black">Content Preview</h3>
          {article.status === 'published' && (
            <Link to={`/blog/${article.blog_domain}/${article.slug}`}>
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="btn btn-ghost text-sm"
              >
                <Eye size={16} />
                View Public
              </motion.button>
            </Link>
          )}
        </div>
        <div className="p-6 max-h-[600px] overflow-y-auto">
          <article
            className="article-content"
            dangerouslySetInnerHTML={{ __html: article.content_html }}
          />
        </div>
      </motion.div>

      {/* Modals */}
      <ConfirmModal
        isOpen={showPublishModal}
        onClose={() => setShowPublishModal(false)}
        onConfirm={handlePublish}
        title="Publish Article"
        message={`Are you sure you want to publish "${article.title}" to ${article.blog_domain}?`}
        confirmText="Publish"
      />

      <ConfirmModal
        isOpen={showDeleteModal}
        onClose={() => setShowDeleteModal(false)}
        onConfirm={handleDelete}
        title="Delete Article"
        message="Are you sure you want to delete this article? This action cannot be undone."
        confirmText="Delete"
        danger
      />
    </div>
  )
}
