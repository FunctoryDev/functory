/**
 * Notification Store
 * Centralized state management for notifications
 */

import { create } from 'zustand'

export const useNotificationStore = create((set, get) => ({
  notifications: [],
  unreadCount: 0,

  // Add a notification
  addNotification: (notification) => {
    const id = Date.now() + Math.random()
    const newNotification = {
      id,
      timestamp: new Date().toISOString(),
      read: false,
      ...notification,
    }

    set((state) => ({
      notifications: [newNotification, ...state.notifications].slice(0, 100), // Keep last 100
      unreadCount: state.unreadCount + 1,
    }))

    // Auto-dismiss success notifications after 5s
    if (notification.type === 'success' && notification.autoDismiss !== false) {
      setTimeout(() => {
        get().removeNotification(id)
      }, 5000)
    }

    return id
  },

  // Remove a notification
  removeNotification: (id) => {
    set((state) => {
      const notification = state.notifications.find(n => n.id === id)
      return {
        notifications: state.notifications.filter(n => n.id !== id),
        unreadCount: notification && !notification.read
          ? Math.max(0, state.unreadCount - 1)
          : state.unreadCount,
      }
    })
  },

  // Mark notification as read
  markAsRead: (id) => {
    set((state) => {
      const notification = state.notifications.find(n => n.id === id)
      if (notification && !notification.read) {
        return {
          notifications: state.notifications.map(n =>
            n.id === id ? { ...n, read: true } : n
          ),
          unreadCount: Math.max(0, state.unreadCount - 1),
        }
      }
      return state
    })
  },

  // Mark all as read
  markAllAsRead: () => {
    set((state) => ({
      notifications: state.notifications.map(n => ({ ...n, read: true })),
      unreadCount: 0,
    }))
  },

  // Clear all notifications
  clearAll: () => {
    set({ notifications: [], unreadCount: 0 })
  },

  // Get notifications by type
  getByType: (type) => {
    return get().notifications.filter(n => n.type === type)
  },

  // Get unread notifications
  getUnread: () => {
    return get().notifications.filter(n => !n.read)
  },
}))

// Notification types
export const NotificationType = {
  SUCCESS: 'success',
  ERROR: 'error',
  WARNING: 'warning',
  INFO: 'info',
  PIPELINE: 'pipeline',
}

// Helper functions to create notifications
export const notify = {
  success: (title, message, options = {}) => {
    useNotificationStore.getState().addNotification({
      type: NotificationType.SUCCESS,
      title,
      message,
      ...options,
    })
  },

  error: (title, message, options = {}) => {
    useNotificationStore.getState().addNotification({
      type: NotificationType.ERROR,
      title,
      message,
      autoDismiss: false,
      ...options,
    })
  },

  warning: (title, message, options = {}) => {
    useNotificationStore.getState().addNotification({
      type: NotificationType.WARNING,
      title,
      message,
      ...options,
    })
  },

  info: (title, message, options = {}) => {
    useNotificationStore.getState().addNotification({
      type: NotificationType.INFO,
      title,
      message,
      ...options,
    })
  },

  pipeline: (stage, status, message, options = {}) => {
    useNotificationStore.getState().addNotification({
      type: NotificationType.PIPELINE,
      title: `Pipeline: ${stage}`,
      message,
      stage,
      status,
      autoDismiss: status === 'completed',
      ...options,
    })
  },
}
