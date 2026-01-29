// src/components/EditorNotification.jsx
import React, { useState, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, XCircle, AlertCircle, Info, X } from "lucide-react";

/**
 * Local notification system for editor pages.
 * Returns a notify function and a NotificationContainer component.
 */
export function useLocalNotification() {
  const [notifications, setNotifications] = useState([]);
  const idCounter = useRef(0);

  const notify = useCallback((message, type = "info", duration = 4000) => {
    const id = ++idCounter.current;
    const notification = { id, message, type };

    setNotifications(prev => [...prev, notification]);

    if (duration > 0) {
      setTimeout(() => {
        setNotifications(prev => prev.filter(n => n.id !== id));
      }, duration);
    }

    return id;
  }, []);

  const dismiss = useCallback((id) => {
    setNotifications(prev => prev.filter(n => n.id !== id));
  }, []);

  const NotificationContainer = useCallback(() => (
    <div className="fixed bottom-4 right-4 z-[9999] flex flex-col gap-2 max-w-sm">
      <AnimatePresence mode="popLayout">
        {notifications.map((notif) => (
          <motion.div
            key={notif.id}
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, x: 100, scale: 0.95 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className={`
              flex items-start gap-3 px-4 py-3 rounded-xl shadow-lg border backdrop-blur-sm
              ${notif.type === "success" ? "bg-emerald-50 border-emerald-200 text-emerald-800" : ""}
              ${notif.type === "error" ? "bg-red-50 border-red-200 text-red-800" : ""}
              ${notif.type === "warning" ? "bg-amber-50 border-amber-200 text-amber-800" : ""}
              ${notif.type === "info" ? "bg-blue-50 border-blue-200 text-blue-800" : ""}
            `}
          >
            <div className="shrink-0 mt-0.5">
              {notif.type === "success" && <CheckCircle2 size={18} className="text-emerald-500" />}
              {notif.type === "error" && <XCircle size={18} className="text-red-500" />}
              {notif.type === "warning" && <AlertCircle size={18} className="text-amber-500" />}
              {notif.type === "info" && <Info size={18} className="text-blue-500" />}
            </div>
            <p className="text-sm font-medium flex-1">{notif.message}</p>
            <button
              onClick={() => dismiss(notif.id)}
              className="shrink-0 p-0.5 rounded hover:bg-black/5 transition-colors"
            >
              <X size={14} className="opacity-50 hover:opacity-100" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  ), [notifications, dismiss]);

  return { notify, NotificationContainer };
}

export default useLocalNotification;
