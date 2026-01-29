// src/pages/DetailFunction/AdminFunctionTransferPanel.jsx
import React, { useState, useEffect, useCallback } from "react";
import { useAuth, apiFetch, cls } from "@/App";
import { Shield, UserPlus, Search, AlertTriangle, Check, Ghost, User, X } from "lucide-react";

/**
 * Panel admin discret pour transférer la propriété d'une fonction.
 * Affiché en bas de page comme un petit icône.
 * STRICTEMENT réservé aux admins.
 */
export default function AdminFunctionTransferPanel({ functionId, currentOwner, onTransferred }) {
  const { me, jwt } = useAuth() || {};
  const [modalOpen, setModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [selectedUser, setSelectedUser] = useState(null);
  const [transferring, setTransferring] = useState(false);
  const [transferResult, setTransferResult] = useState(null);
  const [includeGhosts, setIncludeGhosts] = useState(true);
  const [updateNamespace, setUpdateNamespace] = useState(true);

  // Recherche d'utilisateurs (hook doit être avant tout return conditionnel)
  const searchUsers = useCallback(async () => {
    if (!me?.is_admin) return;
    if (!searchQuery.trim() || searchQuery.length < 2) {
      setSearchResults([]);
      return;
    }

    setSearching(true);
    try {
      const res = await apiFetch(
        `/admin/functions/search-users?q=${encodeURIComponent(searchQuery)}&include_ghosts=${includeGhosts}&limit=20`,
        { jwt }
      );
      setSearchResults(res?.users || []);
    } catch (e) {
      console.error("Search error:", e);
      setSearchResults([]);
    }
    setSearching(false);
  }, [me?.is_admin, searchQuery, includeGhosts, jwt]);

  // Debounce search (hook doit être avant tout return conditionnel)
  useEffect(() => {
    if (!me?.is_admin) return;
    const timer = setTimeout(() => {
      if (searchQuery.length >= 2) {
        searchUsers();
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [me?.is_admin, searchQuery, searchUsers]);

  // Ne pas afficher si pas admin (après tous les hooks)
  if (!me?.is_admin) {
    return null;
  }

  // Reset on modal close
  const closeModal = () => {
    setModalOpen(false);
    setSearchQuery("");
    setSearchResults([]);
    setSelectedUser(null);
    setTransferResult(null);
  };

  // Effectuer le transfert
  const handleTransfer = async () => {
    if (!selectedUser || !functionId) return;

    if (!confirm(`Transférer cette fonction à ${selectedUser.username || selectedUser.email} ?`)) {
      return;
    }

    setTransferring(true);
    setTransferResult(null);
    try {
      const res = await apiFetch("/admin/functions/transfer", {
        method: "POST",
        jwt,
        json: {
          function_id: functionId,
          new_owner_user_id: selectedUser.id,
          update_namespace: updateNamespace,
        },
      });

      setTransferResult({
        success: true,
        message: `Fonction transférée à ${selectedUser.username || selectedUser.email}`,
        data: res,
      });

      // Reset
      setSelectedUser(null);
      setSearchQuery("");
      setSearchResults([]);

      // Callback
      if (onTransferred) {
        onTransferred(res);
      }

      // Auto close after success
      setTimeout(() => closeModal(), 1500);
    } catch (e) {
      setTransferResult({
        success: false,
        message: e?.message || "Erreur lors du transfert",
      });
    }
    setTransferring(false);
  };

  return (
    <>
      {/* Petit bouton discret en bas */}
      <div className="flex justify-center pt-4 pb-2">
        <button
          onClick={() => setModalOpen(true)}
          className="group p-2 rounded-full text-slate-300 hover:text-amber-500 hover:bg-amber-50 transition-all"
          title="Admin: Transférer la propriété"
        >
          <Shield size={14} className="opacity-50 group-hover:opacity-100" />
        </button>
      </div>

      {/* Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          {/* Backdrop */}
          <div
            className="absolute inset-0 bg-slate-900/60 backdrop-blur-sm"
            onClick={closeModal}
          />

          {/* Modal content */}
          <div className="relative w-full max-w-md rounded-2xl border border-amber-200 bg-white shadow-2xl overflow-hidden">
            {/* Header */}
            <div className="flex items-center justify-between px-5 py-4 bg-gradient-to-r from-amber-50 to-orange-50 border-b border-amber-100">
              <div className="flex items-center gap-2">
                <Shield size={16} className="text-amber-600" />
                <h3 className="font-semibold text-slate-900">Transfert de propriété</h3>
              </div>
              <button
                onClick={closeModal}
                className="p-1 rounded-full text-slate-400 hover:text-slate-600 hover:bg-white/50"
              >
                <X size={18} />
              </button>
            </div>

            {/* Body */}
            <div className="p-5 space-y-4">
              {/* Warning */}
              <div className="flex items-start gap-2 p-3 bg-amber-50 rounded-lg border border-amber-100">
                <AlertTriangle size={14} className="text-amber-600 shrink-0 mt-0.5" />
                <p className="text-xs text-amber-800">
                  Action admin. Le transfert modifie le propriétaire de la fonction.
                </p>
              </div>

              {/* Current owner */}
              {currentOwner && (
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                  <p className="text-[10px] uppercase tracking-wide text-slate-400 mb-1">
                    Propriétaire actuel
                  </p>
                  <div className="flex items-center gap-2">
                    {currentOwner.is_ghost ? (
                      <Ghost size={12} className="text-purple-500" />
                    ) : (
                      <User size={12} className="text-slate-400" />
                    )}
                    <span className="text-sm font-medium">
                      {currentOwner.username || currentOwner.id}
                    </span>
                    {currentOwner.is_ghost && (
                      <span className="text-[9px] px-1.5 py-0.5 bg-purple-100 text-purple-600 rounded">
                        Ghost
                      </span>
                    )}
                  </div>
                </div>
              )}

              {/* Search */}
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1.5">
                  Nouveau propriétaire
                </label>
                <div className="relative">
                  <Search
                    size={14}
                    className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                  />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Rechercher par email ou username..."
                    className="w-full pl-9 pr-4 py-2.5 border border-slate-200 rounded-lg text-sm focus:ring-2 focus:ring-amber-200 focus:border-amber-300"
                    autoFocus
                  />
                  {searching && (
                    <div className="absolute right-3 top-1/2 -translate-y-1/2">
                      <div className="w-4 h-4 border-2 border-amber-400 border-t-transparent rounded-full animate-spin" />
                    </div>
                  )}
                </div>
              </div>

              {/* Options */}
              <div className="flex flex-wrap gap-x-4 gap-y-2">
                <label className="flex items-center gap-1.5 cursor-pointer text-xs text-slate-500">
                  <input
                    type="checkbox"
                    checked={includeGhosts}
                    onChange={(e) => setIncludeGhosts(e.target.checked)}
                    className="w-3.5 h-3.5 rounded border-slate-300 text-amber-500 focus:ring-amber-200"
                  />
                  Inclure ghosts
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer text-xs text-slate-500">
                  <input
                    type="checkbox"
                    checked={updateNamespace}
                    onChange={(e) => setUpdateNamespace(e.target.checked)}
                    className="w-3.5 h-3.5 rounded border-slate-300 text-amber-500 focus:ring-amber-200"
                  />
                  Maj namespace
                </label>
              </div>

              {/* Search results */}
              {searchResults.length > 0 && !selectedUser && (
                <div className="max-h-40 overflow-auto border border-slate-200 rounded-lg bg-white divide-y divide-slate-100">
                  {searchResults.map((user) => (
                    <button
                      key={user.id}
                      onClick={() => setSelectedUser(user)}
                      className="w-full flex items-center gap-2.5 px-3 py-2 hover:bg-slate-50 transition-colors text-left"
                    >
                      {user.is_ghost ? (
                        <Ghost size={12} className="text-purple-500 shrink-0" />
                      ) : (
                        <User size={12} className="text-slate-400 shrink-0" />
                      )}
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate">
                          {user.username || "—"}
                        </p>
                        <p className="text-[10px] text-slate-400 truncate">{user.email}</p>
                      </div>
                      {user.is_ghost && (
                        <span className="text-[9px] px-1.5 py-0.5 bg-purple-100 text-purple-600 rounded shrink-0">
                          Ghost
                        </span>
                      )}
                    </button>
                  ))}
                </div>
              )}

              {/* Selected user */}
              {selectedUser && (
                <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Check size={12} className="text-emerald-600" />
                      <span className="text-sm font-medium text-emerald-800">
                        {selectedUser.username || selectedUser.email}
                      </span>
                      {selectedUser.is_ghost && (
                        <span className="text-[9px] px-1.5 py-0.5 bg-purple-100 text-purple-600 rounded">
                          Ghost
                        </span>
                      )}
                    </div>
                    <button
                      onClick={() => setSelectedUser(null)}
                      className="text-[10px] text-slate-500 hover:text-slate-700"
                    >
                      Changer
                    </button>
                  </div>
                </div>
              )}

              {/* Transfer button */}
              {selectedUser && (
                <button
                  onClick={handleTransfer}
                  disabled={transferring}
                  className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg font-medium text-sm bg-amber-500 text-white hover:bg-amber-600 disabled:opacity-50 transition-colors"
                >
                  <UserPlus size={14} />
                  {transferring ? "Transfert..." : "Transférer"}
                </button>
              )}

              {/* Result */}
              {transferResult && (
                <div
                  className={cls(
                    "p-3 rounded-lg text-sm text-center",
                    transferResult.success
                      ? "bg-emerald-50 border border-emerald-200 text-emerald-700"
                      : "bg-rose-50 border border-rose-200 text-rose-700"
                  )}
                >
                  {transferResult.message}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
