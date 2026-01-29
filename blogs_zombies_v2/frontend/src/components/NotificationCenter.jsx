import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Bell, X, CheckCircle, AlertCircle, AlertTriangle, Info,
  Zap, Trash2, CheckCheck, ChevronRight
} from 'lucide-react'
import { useNotificationStore, NotificationType } from '../stores/notificationStore'

const EASE_OUT = [0.16, 1, 0.3, 1]

// Notification icon and colors by type
const notificationConfig = {
  [NotificationType.SUCCESS]: {
    icon: CheckCircle,
    bgColor: 'bg-emerald-50',
    borderColor: 'border-emerald-200',
    iconColor: 'text-emerald-500',
    dotColor: 'bg-emerald-500',
  },
  [NotificationType.ERROR]: {
    icon: AlertCircle,
    bgColor: 'bg-red-50',
    borderColor: 'border-red-200',
    iconColor: 'text-red-500',
    dotColor: 'bg-red-500',
  },
  [NotificationType.WARNING]: {
    icon: AlertTriangle,
    bgColor: 'bg-amber-50',
    borderColor: 'border-amber-200',
    iconColor: 'text-amber-500',
    dotColor: 'bg-amber-500',
  },
  [NotificationType.INFO]: {
    icon: Info,
    bgColor: 'bg-blue-50',
    borderColor: 'border-blue-200',
    iconColor: 'text-blue-500',
    dotColor: 'bg-blue-500',
  },
  [NotificationType.PIPELINE]: {
    icon: Zap,
    bgColor: 'bg-purple-50',
    borderColor: 'border-purple-200',
    iconColor: 'text-purple-500',
    dotColor: 'bg-purple-500',
  },
}

// Single notification item
function NotificationItem({ notification, onDismiss, onRead }) {
  const config = notificationConfig[notification.type] || notificationConfig[NotificationType.INFO]
  const Icon = config.icon

  const timeAgo = (timestamp) => {
    const seconds = Math.floor((new Date() - new Date(timestamp)) / 1000)
    if (seconds < 60) return 'Just now'
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`
    return `${Math.floor(seconds / 86400)}d ago`
  }

  return (
    <motion.div
      initial={{ opacity: 0, x: 20, height: 0 }}
      animate={{ opacity: 1, x: 0, height: 'auto' }}
      exit={{ opacity: 0, x: -20, height: 0 }}
      transition={{ duration: 0.3, ease: EASE_OUT }}
      onClick={() => onRead(notification.id)}
      className={`relative p-4 rounded-xl border transition-all cursor-pointer ${config.bgColor} ${config.borderColor} ${
        notification.read ? 'opacity-60' : ''
      } hover:shadow-md`}
    >
      <div className="flex gap-3">
        <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${config.bgColor}`}>
          <Icon size={18} className={config.iconColor} />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <h4 className="font-semibold text-neutral-900 text-sm">{notification.title}</h4>
            <button
              onClick={(e) => {
                e.stopPropagation()
                onDismiss(notification.id)
              }}
              className="p-1 hover:bg-white/50 rounded-lg transition-colors"
            >
              <X size={14} className="text-neutral-400" />
            </button>
          </div>
          {notification.message && (
            <p className="text-sm text-neutral-600 mt-1 line-clamp-2">{notification.message}</p>
          )}
          <div className="flex items-center justify-between mt-2">
            <span className="text-xs text-neutral-400">{timeAgo(notification.timestamp)}</span>
            {!notification.read && (
              <span className={`w-2 h-2 rounded-full ${config.dotColor}`} />
            )}
          </div>
        </div>
      </div>
    </motion.div>
  )
}

// Toast notification (floating)
function ToastNotification({ notification, onDismiss }) {
  const config = notificationConfig[notification.type] || notificationConfig[NotificationType.INFO]
  const Icon = config.icon

  useEffect(() => {
    if (notification.autoDismiss !== false) {
      const timer = setTimeout(() => onDismiss(notification.id), 5000)
      return () => clearTimeout(timer)
    }
  }, [notification.id, notification.autoDismiss, onDismiss])

  return (
    <motion.div
      initial={{ opacity: 0, y: -20, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -20, scale: 0.95 }}
      transition={{ duration: 0.3, ease: EASE_OUT }}
      className={`flex items-start gap-3 p-4 rounded-xl border shadow-lg ${config.bgColor} ${config.borderColor} max-w-md`}
    >
      <Icon size={20} className={config.iconColor} />
      <div className="flex-1 min-w-0">
        <h4 className="font-semibold text-neutral-900 text-sm">{notification.title}</h4>
        {notification.message && (
          <p className="text-sm text-neutral-600 mt-0.5">{notification.message}</p>
        )}
      </div>
      <button
        onClick={() => onDismiss(notification.id)}
        className="p-1 hover:bg-white/50 rounded-lg transition-colors"
      >
        <X size={14} className="text-neutral-400" />
      </button>
    </motion.div>
  )
}

// Notification bell with dropdown
export function NotificationBell() {
  const [isOpen, setIsOpen] = useState(false)
  const dropdownRef = useRef(null)
  const {
    notifications,
    unreadCount,
    removeNotification,
    markAsRead,
    markAllAsRead,
    clearAll,
  } = useNotificationStore()

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  return (
    <div className="relative" ref={dropdownRef}>
      <motion.button
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        onClick={() => setIsOpen(!isOpen)}
        className="relative p-2 hover:bg-neutral-100 rounded-xl transition-colors"
      >
        <Bell size={20} className="text-neutral-600" />
        {unreadCount > 0 && (
          <motion.span
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 text-white text-xs font-bold rounded-full flex items-center justify-center"
          >
            {unreadCount > 9 ? '9+' : unreadCount}
          </motion.span>
        )}
      </motion.button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 10, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.95 }}
            transition={{ duration: 0.2 }}
            className="absolute right-0 top-full mt-2 w-96 bg-white rounded-2xl border border-neutral-200 shadow-xl z-50 overflow-hidden"
          >
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-neutral-100">
              <div className="flex items-center gap-2">
                <h3 className="font-bold text-neutral-900">Notifications</h3>
                {unreadCount > 0 && (
                  <span className="px-2 py-0.5 bg-red-100 text-red-600 text-xs font-medium rounded-full">
                    {unreadCount} new
                  </span>
                )}
              </div>
              <div className="flex items-center gap-1">
                {unreadCount > 0 && (
                  <button
                    onClick={markAllAsRead}
                    className="p-2 hover:bg-neutral-100 rounded-lg transition-colors"
                    title="Mark all as read"
                  >
                    <CheckCheck size={16} className="text-neutral-400" />
                  </button>
                )}
                {notifications.length > 0 && (
                  <button
                    onClick={clearAll}
                    className="p-2 hover:bg-neutral-100 rounded-lg transition-colors"
                    title="Clear all"
                  >
                    <Trash2 size={16} className="text-neutral-400" />
                  </button>
                )}
              </div>
            </div>

            {/* Notifications list */}
            <div className="max-h-96 overflow-y-auto p-2 space-y-2">
              {notifications.length === 0 ? (
                <div className="py-8 text-center">
                  <Bell size={32} className="mx-auto mb-2 text-neutral-300" />
                  <p className="text-neutral-500 text-sm">No notifications yet</p>
                </div>
              ) : (
                <AnimatePresence>
                  {notifications.map((notification) => (
                    <NotificationItem
                      key={notification.id}
                      notification={notification}
                      onDismiss={removeNotification}
                      onRead={markAsRead}
                    />
                  ))}
                </AnimatePresence>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

// Toast container (for floating notifications)
export function ToastContainer() {
  const { notifications, removeNotification } = useNotificationStore()

  // Only show the 3 most recent notifications as toasts
  const recentNotifications = notifications
    .filter(n => !n.read && Date.now() - new Date(n.timestamp).getTime() < 10000)
    .slice(0, 3)

  return (
    <div className="fixed top-4 right-4 z-50 space-y-2">
      <AnimatePresence>
        {recentNotifications.map((notification) => (
          <ToastNotification
            key={notification.id}
            notification={notification}
            onDismiss={removeNotification}
          />
        ))}
      </AnimatePresence>
    </div>
  )
}

export default NotificationBell
