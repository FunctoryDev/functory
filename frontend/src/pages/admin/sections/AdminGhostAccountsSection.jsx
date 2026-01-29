// src/pages/admin/sections/AdminGhostAccountsSection.jsx
import React, { useState, useCallback } from "react";
import { useApi, apiFetch, fmtInt, cls, Button, Input, useAuth } from "@/App";
import { Section, MetricCard, Table, StatusBadge, Card, Badge } from "../AdminUI";

// Helper pour faire des appels API authentifiés
function useAuthFetch() {
  const { jwt } = useAuth() || {};
  return useCallback(
    (path, options = {}) => apiFetch(path, { ...options, jwt }),
    [jwt]
  );
}

// ============================================================================
// Composant principal
// ============================================================================

export function AdminGhostAccountsSection() {
  const [tab, setTab] = useState("accounts"); // accounts | rules | logs | automations

  return (
    <div className="space-y-6">
      {/* Stats */}
      <GhostStats />

      {/* Tabs */}
      <div className="flex gap-2 border-b border-neutral-200 pb-2 flex-wrap">
        <button
          onClick={() => setTab("accounts")}
          className={cls(
            "px-4 py-2 text-sm font-medium rounded-t-lg transition-colors",
            tab === "accounts"
              ? "bg-white border border-b-0 border-neutral-200 text-neutral-900"
              : "text-neutral-500 hover:text-neutral-700"
          )}
        >
          Comptes fantomes
        </button>
        <button
          onClick={() => setTab("rules")}
          className={cls(
            "px-4 py-2 text-sm font-medium rounded-t-lg transition-colors",
            tab === "rules"
              ? "bg-white border border-b-0 border-neutral-200 text-neutral-900"
              : "text-neutral-500 hover:text-neutral-700"
          )}
        >
          Regles Like/Follow
        </button>
        <button
          onClick={() => setTab("logs")}
          className={cls(
            "px-4 py-2 text-sm font-medium rounded-t-lg transition-colors",
            tab === "logs"
              ? "bg-white border border-b-0 border-neutral-200 text-neutral-900"
              : "text-neutral-500 hover:text-neutral-700"
          )}
        >
          Historique actions
        </button>
        <button
          onClick={() => setTab("automations")}
          className={cls(
            "px-4 py-2 text-sm font-medium rounded-t-lg transition-colors",
            tab === "automations"
              ? "bg-white border border-b-0 border-neutral-200 text-neutral-900"
              : "text-neutral-500 hover:text-neutral-700"
          )}
        >
          Automatisations
        </button>
      </div>

      {/* Content */}
      {tab === "accounts" && <GhostAccountsTab />}
      {tab === "rules" && <GhostRulesTab />}
      {tab === "logs" && <GhostLogsTab />}
      {tab === "automations" && <GhostAutomationsTab />}
    </div>
  );
}

// ============================================================================
// Stats Section
// ============================================================================

function GhostStats() {
  const { data, loading } = useApi("/admin/ghost-accounts/stats");
  const { data: logsData } = useApi("/admin/ghost-accounts/logs/list?limit=1");

  if (loading) {
    return (
      <Section title="Ghost Accounts" subtitle="Comptes automatises pour animer la plateforme.">
        <div className="grid gap-4 md:grid-cols-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-24 rounded-2xl bg-neutral-100 animate-pulse" />
          ))}
        </div>
      </Section>
    );
  }

  const accounts = data?.accounts || {};
  const actions = data?.actions || {};
  const automations = data?.automations || {};

  return (
    <Section title="Ghost Accounts" subtitle="Comptes automatises pour animer la plateforme.">
      <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-6">
        <MetricCard label="Total comptes" value={accounts.total} />
        <MetricCard label="Actifs" value={accounts.active} hint={`${accounts.inactive || 0} inactifs`} />
        <MetricCard label="Automation ON" value={accounts.automation_enabled} />
        <MetricCard label="Actions meta" value={actions.total_performed} hint="Cumul meta" />
        <MetricCard label="Actions loggees" value={logsData?.total || 0} hint="Historique complet" />
        <MetricCard label="Regles actives" value={automations.active} />
      </div>
    </Section>
  );
}

// ============================================================================
// Accounts Tab
// ============================================================================

function GhostAccountsTab() {
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showBulkModal, setShowBulkModal] = useState(false);
  const { data, loading, refetch } = useApi("/admin/ghost-accounts/list?limit=100");

  return (
    <div className="space-y-4">
      {/* Create buttons */}
      <div className="flex gap-2">
        <Button size="sm" onClick={() => setShowCreateModal(true)}>
          + Creer un compte
        </Button>
        <Button size="sm" variant="outline" onClick={() => setShowBulkModal(true)}>
          Creer en masse
        </Button>
        <Button size="sm" variant="outline" onClick={() => refetch?.()}>
          Rafraichir
        </Button>
      </div>

      {/* Accounts list */}
      <Section title="Liste des comptes" subtitle={`${data?.total || 0} comptes fantomes`}>
        {loading ? (
          <div className="space-y-2">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="h-12 rounded bg-neutral-100 animate-pulse" />
            ))}
          </div>
        ) : (
          <Table
            columns={[
              {
                key: "user",
                header: "Compte",
                render: (r) => (
                  <div>
                    <div className="font-medium text-xs">{r.username || "—"}</div>
                    <div className="text-[10px] text-neutral-500">{r.email}</div>
                  </div>
                ),
              },
              {
                key: "persona",
                header: "Persona",
                render: (r) => (
                  <div className="text-xs">
                    {r.meta?.persona_name || <span className="text-neutral-400">Non defini</span>}
                  </div>
                ),
              },
              {
                key: "status",
                header: "Statut",
                render: (r) => (
                  <div className="flex gap-1">
                    <StatusBadge status={r.is_active ? "success" : "failed"} />
                    {r.meta?.automation_enabled && (
                      <Badge>AUTO</Badge>
                    )}
                  </div>
                ),
              },
              {
                key: "actions",
                header: "Actions",
                render: (r) => (
                  <span className="text-xs">{fmtInt(r.meta?.total_actions_performed || 0)}</span>
                ),
              },
              {
                key: "created",
                header: "Cree le",
                render: (r) =>
                  r.created_at
                    ? new Date(r.created_at).toLocaleDateString("fr-FR", {
                        day: "2-digit",
                        month: "short",
                        year: "numeric",
                      })
                    : "—",
              },
              {
                key: "controls",
                header: "",
                render: (r) => <AccountActions account={r} onUpdate={refetch} />,
              },
            ]}
            rows={data?.items || []}
            empty="Aucun compte fantome."
          />
        )}
      </Section>

      {/* Modals */}
      {showCreateModal && (
        <CreateAccountModal onClose={() => setShowCreateModal(false)} onCreated={refetch} />
      )}
      {showBulkModal && (
        <BulkCreateModal onClose={() => setShowBulkModal(false)} onCreated={refetch} />
      )}
    </div>
  );
}

// ============================================================================
// Account Actions
// ============================================================================

function AccountActions({ account, onUpdate }) {
  const [loading, setLoading] = useState(false);
  const authFetch = useAuthFetch();

  const toggleActive = async () => {
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/${account.id}/toggle-active`, { method: "POST" });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const toggleAutomation = async () => {
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/${account.id}/toggle-automation`, { method: "POST" });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const deleteAccount = async () => {
    if (!confirm("Supprimer ce compte fantome ?")) return;
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/${account.id}`, { method: "DELETE" });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  return (
    <div className="flex gap-1">
      <button
        onClick={toggleActive}
        disabled={loading}
        className="text-[10px] px-2 py-1 rounded bg-neutral-100 hover:bg-neutral-200 transition-colors"
        title={account.is_active ? "Desactiver" : "Activer"}
      >
        {account.is_active ? "OFF" : "ON"}
      </button>
      <button
        onClick={toggleAutomation}
        disabled={loading}
        className="text-[10px] px-2 py-1 rounded bg-neutral-100 hover:bg-neutral-200 transition-colors"
        title="Toggle automation"
      >
        AUTO
      </button>
      <button
        onClick={deleteAccount}
        disabled={loading}
        className="text-[10px] px-2 py-1 rounded bg-rose-100 hover:bg-rose-200 text-rose-700 transition-colors"
        title="Supprimer"
      >
        DEL
      </button>
    </div>
  );
}

// ============================================================================
// Create Account Modal
// ============================================================================

function CreateAccountModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    email: "",
    username: "",
    password: "",
    persona_name: "",
    persona_bio: "",
    max_actions_per_day: 10,
  });
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const authFetch = useAuthFetch();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await authFetch("/admin/ghost-accounts/create", {
        method: "POST",
        json: {
          email: form.email || null,
          username: form.username || null,
          password: form.password || null,
          persona_name: form.persona_name || null,
          persona_bio: form.persona_bio || null,
          max_actions_per_day: form.max_actions_per_day,
        },
      });
      setResult(res);
      onCreated?.();
    } catch (e) {
      alert(e.message || "Erreur");
    }
    setLoading(false);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white rounded-2xl p-6 w-full max-w-md max-h-[90vh] overflow-auto">
        <h3 className="text-lg font-semibold mb-4">Creer un compte fantome</h3>

        {result ? (
          <div className="space-y-4">
            <div className="p-4 bg-emerald-50 rounded-lg">
              <p className="text-sm font-medium text-emerald-700">Compte cree !</p>
              <div className="mt-2 space-y-1 text-xs font-mono">
                <p>Email: {result.credentials?.email}</p>
                <p>Username: {result.credentials?.username}</p>
                <p>Password: {result.credentials?.password}</p>
              </div>
            </div>
            <Button onClick={onClose} className="w-full">
              Fermer
            </Button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium mb-1">Email (optionnel)</label>
              <Input
                type="email"
                placeholder="genere automatiquement si vide"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Username (optionnel)</label>
              <Input
                placeholder="genere automatiquement si vide"
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Password (optionnel)</label>
              <Input
                type="password"
                placeholder="genere automatiquement si vide"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Nom du persona</label>
              <Input
                placeholder="Ex: Jean Dupont"
                value={form.persona_name}
                onChange={(e) => setForm({ ...form, persona_name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Bio</label>
              <textarea
                className="w-full px-3 py-2 border rounded-lg text-sm"
                rows={3}
                placeholder="Description du persona..."
                value={form.persona_bio}
                onChange={(e) => setForm({ ...form, persona_bio: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Max actions/jour</label>
              <Input
                type="number"
                min={1}
                max={100}
                value={form.max_actions_per_day}
                onChange={(e) => setForm({ ...form, max_actions_per_day: parseInt(e.target.value) || 10 })}
              />
            </div>

            <div className="flex gap-2">
              <Button type="button" variant="outline" onClick={onClose} className="flex-1">
                Annuler
              </Button>
              <Button type="submit" disabled={loading} className="flex-1">
                {loading ? "Creation..." : "Creer"}
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

// ============================================================================
// Bulk Create Modal
// ============================================================================

function BulkCreateModal({ onClose, onCreated }) {
  const [step, setStep] = useState("config"); // config | suggestions | result
  const [form, setForm] = useState({
    count: 5,
    style: "mixed",
    language: "mixed",
    max_actions_per_day: 10,
  });
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const authFetch = useAuthFetch();

  // Etape 1: Generer les suggestions via GPT
  const handleGenerate = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await authFetch("/admin/ghost-accounts/generate-names", {
        method: "POST",
        json: {
          count: form.count,
          style: form.style,
          language: form.language,
        },
      });
      setSuggestions(res.accounts || []);
      setStep("suggestions");
    } catch (e) {
      alert(e.message || "Erreur lors de la generation");
    }
    setLoading(false);
  };

  // Modifier une suggestion
  const updateSuggestion = (index, field, value) => {
    const updated = [...suggestions];
    updated[index] = { ...updated[index], [field]: value };
    setSuggestions(updated);
  };

  // Supprimer une suggestion
  const removeSuggestion = (index) => {
    setSuggestions(suggestions.filter((_, i) => i !== index));
  };

  // Etape 2: Creer les comptes avec les suggestions validees
  const handleCreate = async () => {
    if (suggestions.length === 0) {
      alert("Aucun compte a creer");
      return;
    }
    setLoading(true);
    try {
      const res = await authFetch("/admin/ghost-accounts/bulk-create-from-suggestions", {
        method: "POST",
        json: {
          accounts: suggestions,
          max_actions_per_day: form.max_actions_per_day,
        },
      });
      setResult(res);
      setStep("result");
      onCreated?.();
    } catch (e) {
      alert(e.message || "Erreur lors de la creation");
    }
    setLoading(false);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white rounded-2xl p-6 w-full max-w-2xl max-h-[90vh] overflow-auto">

        {/* Etape 1: Configuration */}
        {step === "config" && (
          <>
            <h3 className="text-lg font-semibold mb-4">Creation en masse - Configuration</h3>
            <form onSubmit={handleGenerate} className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Nombre de comptes</label>
                  <Input
                    type="number"
                    min={1}
                    max={20}
                    value={form.count}
                    onChange={(e) => setForm({ ...form, count: parseInt(e.target.value) || 1 })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Max actions/jour</label>
                  <Input
                    type="number"
                    min={1}
                    max={100}
                    value={form.max_actions_per_day}
                    onChange={(e) => setForm({ ...form, max_actions_per_day: parseInt(e.target.value) || 10 })}
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Style</label>
                  <select
                    className="w-full px-3 py-2 border rounded-lg text-sm"
                    value={form.style}
                    onChange={(e) => setForm({ ...form, style: e.target.value })}
                  >
                    <option value="mixed">Mixte</option>
                    <option value="tech">Tech / Dev</option>
                    <option value="casual">Casual</option>
                    <option value="professional">Professionnel</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Langue</label>
                  <select
                    className="w-full px-3 py-2 border rounded-lg text-sm"
                    value={form.language}
                    onChange={(e) => setForm({ ...form, language: e.target.value })}
                  >
                    <option value="mixed">Mixte FR/EN</option>
                    <option value="fr">Francais</option>
                    <option value="en">Anglais</option>
                  </select>
                </div>
              </div>
              <p className="text-[10px] text-neutral-500">
                GPT va generer des suggestions de noms que vous pourrez modifier avant creation.
              </p>
              <div className="flex gap-2">
                <Button type="button" variant="outline" onClick={onClose} className="flex-1">
                  Annuler
                </Button>
                <Button type="submit" disabled={loading} className="flex-1">
                  {loading ? "Generation..." : "Generer les suggestions"}
                </Button>
              </div>
            </form>
          </>
        )}

        {/* Etape 2: Validation des suggestions */}
        {step === "suggestions" && (
          <>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Valider les comptes ({suggestions.length})</h3>
              <button
                onClick={() => setStep("config")}
                className="text-xs text-neutral-500 hover:text-neutral-700"
              >
                Retour
              </button>
            </div>
            <p className="text-xs text-neutral-500 mb-4">
              Modifiez ou supprimez les suggestions avant de creer les comptes.
            </p>
            <div className="space-y-3 max-h-96 overflow-auto mb-4">
              {suggestions.map((acc, i) => (
                <div key={i} className="p-3 bg-neutral-50 rounded-lg border">
                  <div className="flex items-start gap-3">
                    <div className="flex-1 space-y-2">
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="block text-[10px] text-neutral-500 mb-0.5">Persona</label>
                          <input
                            className="w-full px-2 py-1 border rounded text-sm"
                            value={acc.persona_name}
                            onChange={(e) => updateSuggestion(i, "persona_name", e.target.value)}
                          />
                        </div>
                        <div>
                          <label className="block text-[10px] text-neutral-500 mb-0.5">Username</label>
                          <input
                            className="w-full px-2 py-1 border rounded text-sm font-mono"
                            value={acc.username}
                            onChange={(e) => updateSuggestion(i, "username", e.target.value)}
                          />
                        </div>
                      </div>
                      <div>
                        <label className="block text-[10px] text-neutral-500 mb-0.5">Bio</label>
                        <input
                          className="w-full px-2 py-1 border rounded text-sm"
                          value={acc.bio || ""}
                          onChange={(e) => updateSuggestion(i, "bio", e.target.value)}
                          placeholder="Bio optionnelle..."
                        />
                      </div>
                    </div>
                    <button
                      onClick={() => removeSuggestion(i)}
                      className="p-1 text-rose-500 hover:bg-rose-50 rounded"
                      title="Supprimer"
                    >
                      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                </div>
              ))}
              {suggestions.length === 0 && (
                <p className="text-center text-neutral-500 py-4">Aucune suggestion</p>
              )}
            </div>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={handleGenerate}
                disabled={loading}
                className="flex-1"
              >
                {loading ? "..." : "Regenerer"}
              </Button>
              <Button
                onClick={handleCreate}
                disabled={loading || suggestions.length === 0}
                className="flex-1"
              >
                {loading ? "Creation..." : `Creer ${suggestions.length} comptes`}
              </Button>
            </div>
          </>
        )}

        {/* Etape 3: Resultat */}
        {step === "result" && result && (
          <>
            <h3 className="text-lg font-semibold mb-4">Comptes crees</h3>
            <div className="p-4 bg-emerald-50 rounded-lg mb-4">
              <p className="text-sm font-medium text-emerald-700">
                {result.created_count} comptes crees avec succes !
              </p>
              {result.errors?.length > 0 && (
                <p className="text-xs text-amber-600 mt-1">
                  {result.errors.length} erreur(s)
                </p>
              )}
            </div>
            <div className="max-h-60 overflow-auto text-xs font-mono space-y-2 mb-4">
              {result.accounts?.map((acc, i) => (
                <div key={i} className="p-2 bg-neutral-50 rounded border">
                  <p><span className="text-neutral-500">Persona:</span> {acc.persona_name}</p>
                  <p><span className="text-neutral-500">Username:</span> {acc.username}</p>
                  <p><span className="text-neutral-500">Email:</span> {acc.email}</p>
                  <p><span className="text-neutral-500">Password:</span> {acc.password}</p>
                </div>
              ))}
            </div>
            <Button onClick={onClose} className="w-full">
              Fermer
            </Button>
          </>
        )}
      </div>
    </div>
  );
}

// ============================================================================
// Logs Tab (Historique des actions)
// ============================================================================

function GhostLogsTab() {
  const [filters, setFilters] = useState({
    action_type: "",
    status: "",
    ghost_user_id: "",
  });
  const [page, setPage] = useState(0);
  const limit = 50;

  // Construire l'URL avec les filtres
  const buildUrl = () => {
    const params = new URLSearchParams();
    params.set("limit", limit);
    params.set("offset", page * limit);
    if (filters.action_type) params.set("action_type", filters.action_type);
    if (filters.status) params.set("status", filters.status);
    if (filters.ghost_user_id) params.set("ghost_user_id", filters.ghost_user_id);
    return `/admin/ghost-accounts/logs/list?${params.toString()}`;
  };

  const { data, loading, refetch } = useApi(buildUrl());
  const { data: ghostsData } = useApi("/admin/ghost-accounts/list?limit=200");

  const handleFilterChange = (key, value) => {
    setFilters({ ...filters, [key]: value });
    setPage(0);
  };

  // Labels pour les types d'action
  const actionTypeLabels = {
    like_function: { label: "Like", color: "bg-emerald-100 text-emerald-700", icon: "heart" },
    follow_user: { label: "Follow", color: "bg-blue-100 text-blue-700", icon: "user-plus" },
    rate_function: { label: "Note", color: "bg-amber-100 text-amber-700", icon: "star" },
    run_function: { label: "Run", color: "bg-purple-100 text-purple-700", icon: "play" },
    comment_article: { label: "Comment", color: "bg-cyan-100 text-cyan-700", icon: "message" },
  };

  const statusLabels = {
    success: { label: "Succes", color: "bg-emerald-100 text-emerald-700" },
    pending: { label: "En cours", color: "bg-amber-100 text-amber-700" },
    failed: { label: "Echec", color: "bg-rose-100 text-rose-700" },
  };

  return (
    <div className="space-y-4">
      {/* Filtres */}
      <Section
        title="Historique des actions"
        subtitle="Toutes les actions effectuees par les comptes fantomes"
      >
        <div className="flex flex-wrap gap-3 mb-4">
          {/* Filtre par type d'action */}
          <div>
            <label className="block text-[10px] text-neutral-500 mb-1">Type d'action</label>
            <select
              className="px-3 py-1.5 border rounded-lg text-xs"
              value={filters.action_type}
              onChange={(e) => handleFilterChange("action_type", e.target.value)}
            >
              <option value="">Tous les types</option>
              <option value="like_function">Likes</option>
              <option value="follow_user">Follows</option>
              <option value="rate_function">Notes</option>
              <option value="run_function">Runs</option>
              <option value="comment_article">Commentaires</option>
            </select>
          </div>

          {/* Filtre par statut */}
          <div>
            <label className="block text-[10px] text-neutral-500 mb-1">Statut</label>
            <select
              className="px-3 py-1.5 border rounded-lg text-xs"
              value={filters.status}
              onChange={(e) => handleFilterChange("status", e.target.value)}
            >
              <option value="">Tous les statuts</option>
              <option value="success">Succes</option>
              <option value="pending">En cours</option>
              <option value="failed">Echec</option>
            </select>
          </div>

          {/* Filtre par ghost */}
          <div>
            <label className="block text-[10px] text-neutral-500 mb-1">Compte ghost</label>
            <select
              className="px-3 py-1.5 border rounded-lg text-xs min-w-[150px]"
              value={filters.ghost_user_id}
              onChange={(e) => handleFilterChange("ghost_user_id", e.target.value)}
            >
              <option value="">Tous les ghosts</option>
              {ghostsData?.items?.map((ghost) => (
                <option key={ghost.id} value={ghost.id}>
                  {ghost.username || ghost.email}
                </option>
              ))}
            </select>
          </div>

          {/* Bouton rafraichir */}
          <div className="flex items-end">
            <Button size="sm" variant="outline" onClick={() => refetch?.()}>
              Rafraichir
            </Button>
          </div>
        </div>

        {/* Stats rapides */}
        <div className="flex gap-4 mb-4 text-xs">
          <span className="text-neutral-500">
            Total: <strong className="text-neutral-900">{data?.total || 0}</strong> actions
          </span>
          {data?.total > 0 && (
            <span className="text-neutral-500">
              Page {page + 1} / {Math.ceil((data?.total || 0) / limit)}
            </span>
          )}
        </div>

        {/* Liste des logs */}
        {loading ? (
          <div className="space-y-2">
            {Array.from({ length: 10 }).map((_, i) => (
              <div key={i} className="h-14 rounded bg-neutral-100 animate-pulse" />
            ))}
          </div>
        ) : data?.items?.length > 0 ? (
          <>
            <Table
              columns={[
                {
                  key: "date",
                  header: "Date",
                  render: (r) => (
                    <div className="text-xs">
                      {r.created_at
                        ? new Date(r.created_at).toLocaleString("fr-FR", {
                            day: "2-digit",
                            month: "short",
                            hour: "2-digit",
                            minute: "2-digit",
                          })
                        : "—"}
                    </div>
                  ),
                },
                {
                  key: "ghost",
                  header: "Ghost",
                  render: (r) => {
                    const ghost = ghostsData?.items?.find((g) => g.id === r.ghost_user_id);
                    return (
                      <div className="text-xs font-medium">
                        {ghost?.username || r.ghost_user_id?.slice(0, 8) + "..."}
                      </div>
                    );
                  },
                },
                {
                  key: "action",
                  header: "Action",
                  render: (r) => {
                    const info = actionTypeLabels[r.action_type] || {
                      label: r.action_type,
                      color: "bg-neutral-100",
                    };
                    return (
                      <span className={cls("px-2 py-0.5 text-[10px] font-medium rounded", info.color)}>
                        {info.label}
                      </span>
                    );
                  },
                },
                {
                  key: "details",
                  header: "Details",
                  render: (r) => {
                    const details = r.action_details || {};
                    if (r.action_type === "like_function") {
                      return (
                        <div className="text-xs text-neutral-600">
                          {details.function_slug || details.function_id?.slice(0, 8) || "—"}
                        </div>
                      );
                    }
                    if (r.action_type === "follow_user") {
                      return (
                        <div className="text-xs text-neutral-600">
                          {details.followed_username || details.followed_user_id?.slice(0, 8) || "—"}
                        </div>
                      );
                    }
                    if (r.action_type === "rate_function") {
                      return (
                        <div className="text-xs text-neutral-600">
                          {details.function_slug} - Note: {details.rating}/5
                        </div>
                      );
                    }
                    return (
                      <div className="text-xs text-neutral-500 max-w-[200px] truncate">
                        {JSON.stringify(details)}
                      </div>
                    );
                  },
                },
                {
                  key: "status",
                  header: "Statut",
                  render: (r) => {
                    const info = statusLabels[r.status] || { label: r.status, color: "bg-neutral-100" };
                    return (
                      <span className={cls("px-2 py-0.5 text-[10px] font-medium rounded", info.color)}>
                        {info.label}
                      </span>
                    );
                  },
                },
                {
                  key: "error",
                  header: "",
                  render: (r) =>
                    r.error_message ? (
                      <span
                        className="text-[10px] text-rose-600 cursor-help"
                        title={r.error_message}
                      >
                        Erreur
                      </span>
                    ) : null,
                },
              ]}
              rows={data?.items || []}
              empty="Aucune action enregistree."
            />

            {/* Pagination */}
            {data?.total > limit && (
              <div className="flex justify-center gap-2 mt-4">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page === 0}
                  onClick={() => setPage(page - 1)}
                >
                  Precedent
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={(page + 1) * limit >= data?.total}
                  onClick={() => setPage(page + 1)}
                >
                  Suivant
                </Button>
              </div>
            )}
          </>
        ) : (
          <Card hover={false} className="p-6 text-center text-neutral-500">
            Aucune action enregistree pour les filtres selectionnes.
          </Card>
        )}
      </Section>
    </div>
  );
}

// ============================================================================
// Rules Tab (Like/Follow)
// ============================================================================

function GhostRulesTab() {
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [quickActionLoading, setQuickActionLoading] = useState(null);
  const [quickActionResult, setQuickActionResult] = useState(null);
  const { data, loading, refetch } = useApi("/admin/ghost-accounts/rules/list");
  const authFetch = useAuthFetch();

  // Actions rapides
  const executeQuickLike = async (targetType) => {
    setQuickActionLoading(`like_${targetType}`);
    setQuickActionResult(null);
    try {
      const res = await authFetch("/admin/ghost-accounts/actions/execute-likes", {
        method: "POST",
        json: {
          ghost_count: 5,
          target_type: targetType,
          exclude_already_liked: true,
        },
      });
      setQuickActionResult({
        type: "like",
        success: true,
        count: res.likes_created,
        details: res.likes,
      });
    } catch (e) {
      setQuickActionResult({ type: "like", success: false, error: e.message });
    }
    setQuickActionLoading(null);
  };

  const executeQuickFollow = async (targetType) => {
    setQuickActionLoading(`follow_${targetType}`);
    setQuickActionResult(null);
    try {
      const res = await authFetch("/admin/ghost-accounts/actions/execute-follows", {
        method: "POST",
        json: {
          ghost_count: 5,
          target_type: targetType,
          exclude_ghosts: true,
          exclude_already_followed: true,
        },
      });
      setQuickActionResult({
        type: "follow",
        success: true,
        count: res.follows_created,
        details: res.follows,
      });
    } catch (e) {
      setQuickActionResult({ type: "follow", success: false, error: e.message });
    }
    setQuickActionLoading(null);
  };

  return (
    <div className="space-y-6">
      {/* Actions rapides */}
      <Section
        title="Actions rapides"
        subtitle="Executer des likes ou follows immediatement avec 5 ghosts"
      >
        <div className="grid gap-4 md:grid-cols-2">
          {/* Likes rapides */}
          <Card hover={false} className="p-4">
            <h4 className="font-medium text-sm mb-3">Likes rapides</h4>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => executeQuickLike("popular")}
                disabled={quickActionLoading}
                className="px-3 py-1.5 text-xs bg-emerald-100 text-emerald-700 rounded-lg hover:bg-emerald-200 transition-colors disabled:opacity-50"
              >
                {quickActionLoading === "like_popular" ? "..." : "Populaires"}
              </button>
              <button
                onClick={() => executeQuickLike("recent")}
                disabled={quickActionLoading}
                className="px-3 py-1.5 text-xs bg-blue-100 text-blue-700 rounded-lg hover:bg-blue-200 transition-colors disabled:opacity-50"
              >
                {quickActionLoading === "like_recent" ? "..." : "Recentes"}
              </button>
              <button
                onClick={() => executeQuickLike("random")}
                disabled={quickActionLoading}
                className="px-3 py-1.5 text-xs bg-purple-100 text-purple-700 rounded-lg hover:bg-purple-200 transition-colors disabled:opacity-50"
              >
                {quickActionLoading === "like_random" ? "..." : "Aleatoire"}
              </button>
            </div>
          </Card>

          {/* Follows rapides */}
          <Card hover={false} className="p-4">
            <h4 className="font-medium text-sm mb-3">Follows rapides</h4>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => executeQuickFollow("creators")}
                disabled={quickActionLoading}
                className="px-3 py-1.5 text-xs bg-amber-100 text-amber-700 rounded-lg hover:bg-amber-200 transition-colors disabled:opacity-50"
              >
                {quickActionLoading === "follow_creators" ? "..." : "Createurs"}
              </button>
              <button
                onClick={() => executeQuickFollow("active")}
                disabled={quickActionLoading}
                className="px-3 py-1.5 text-xs bg-cyan-100 text-cyan-700 rounded-lg hover:bg-cyan-200 transition-colors disabled:opacity-50"
              >
                {quickActionLoading === "follow_active" ? "..." : "Actifs"}
              </button>
              <button
                onClick={() => executeQuickFollow("random")}
                disabled={quickActionLoading}
                className="px-3 py-1.5 text-xs bg-pink-100 text-pink-700 rounded-lg hover:bg-pink-200 transition-colors disabled:opacity-50"
              >
                {quickActionLoading === "follow_random" ? "..." : "Aleatoire"}
              </button>
            </div>
          </Card>
        </div>

        {/* Resultat action rapide */}
        {quickActionResult && (
          <div
            className={cls(
              "mt-4 p-4 rounded-lg text-sm",
              quickActionResult.success
                ? "bg-emerald-50 border border-emerald-200"
                : "bg-rose-50 border border-rose-200"
            )}
          >
            {quickActionResult.success ? (
              <>
                <p className="font-medium text-emerald-700">
                  {quickActionResult.count} {quickActionResult.type === "like" ? "likes" : "follows"} crees !
                </p>
                {quickActionResult.details?.length > 0 && (
                  <div className="mt-2 text-xs text-emerald-600 max-h-32 overflow-auto">
                    {quickActionResult.details.map((d, i) => (
                      <div key={i}>
                        {quickActionResult.type === "like"
                          ? `${d.ghost_username} a like ${d.function_slug}`
                          : `${d.ghost_username} suit ${d.followed_username}`}
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <p className="text-rose-700">Erreur: {quickActionResult.error}</p>
            )}
          </div>
        )}
      </Section>

      {/* Liste des regles */}
      <Section
        title="Regles automatiques"
        subtitle={`${data?.count || 0} regles configurees`}
      >
        <div className="flex gap-2 mb-4">
          <Button size="sm" onClick={() => setShowCreateModal(true)}>
            + Creer une regle
          </Button>
          <Button size="sm" variant="outline" onClick={() => refetch?.()}>
            Rafraichir
          </Button>
        </div>

        {loading ? (
          <div className="space-y-2">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="h-20 rounded bg-neutral-100 animate-pulse" />
            ))}
          </div>
        ) : data?.rules?.length > 0 ? (
          <div className="space-y-3">
            {data.rules.map((rule) => (
              <RuleCard key={rule.id} rule={rule} onUpdate={refetch} />
            ))}
          </div>
        ) : (
          <Card hover={false} className="p-6 text-center text-neutral-500">
            Aucune regle configuree. Creez-en une pour automatiser les likes/follows.
          </Card>
        )}
      </Section>

      {/* Modal creation */}
      {showCreateModal && (
        <CreateRuleModal
          onClose={() => setShowCreateModal(false)}
          onCreated={() => {
            refetch?.();
            setShowCreateModal(false);
          }}
        />
      )}
    </div>
  );
}

// ============================================================================
// Rule Card
// ============================================================================

function RuleCard({ rule, onUpdate }) {
  const [loading, setLoading] = useState(false);
  const [executeResult, setExecuteResult] = useState(null);
  const authFetch = useAuthFetch();

  const executeRule = async () => {
    setLoading(true);
    setExecuteResult(null);
    try {
      const res = await authFetch(`/admin/ghost-accounts/rules/${rule.id}/execute`, {
        method: "POST",
      });
      setExecuteResult({
        success: true,
        data: res.execution_result,
      });
      onUpdate?.();
    } catch (e) {
      setExecuteResult({ success: false, error: e.message });
    }
    setLoading(false);
  };

  const toggleRule = async () => {
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/automations/${rule.id}/toggle`, {
        method: "POST",
      });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const deleteRule = async () => {
    if (!confirm("Supprimer cette regle ?")) return;
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/automations/${rule.id}`, {
        method: "DELETE",
      });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const actionTypeLabels = {
    like_function: { label: "Like", color: "bg-emerald-100 text-emerald-700" },
    follow_user: { label: "Follow", color: "bg-blue-100 text-blue-700" },
  };
  const actionInfo = actionTypeLabels[rule.action_type] || { label: rule.action_type, color: "bg-neutral-100" };

  return (
    <Card hover={false} className="p-4">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span className={cls("px-2 py-0.5 text-[10px] font-medium rounded", actionInfo.color)}>
              {actionInfo.label}
            </span>
            <StatusBadge status={rule.is_active ? "success" : "failed"} />
            <span className="text-xs text-neutral-500">
              {rule.ghost_count} ghosts
            </span>
          </div>
          <h4 className="font-medium text-sm">{rule.name}</h4>
          <div className="text-[10px] text-neutral-500 mt-1">
            Frequence: {rule.frequency_minutes < 60
              ? `${rule.frequency_minutes}min`
              : `${Math.floor(rule.frequency_minutes / 60)}h`}
            {" | "}
            Stats: {rule.successful_runs}/{rule.total_runs} succes
            {rule.last_run_at && (
              <>
                {" | "}
                Dernier: {new Date(rule.last_run_at).toLocaleString("fr-FR", {
                  day: "2-digit",
                  month: "short",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </>
            )}
          </div>

          {/* Resultat execution */}
          {executeResult && (
            <div
              className={cls(
                "mt-2 p-2 rounded text-[10px]",
                executeResult.success ? "bg-emerald-50" : "bg-rose-50"
              )}
            >
              {executeResult.success ? (
                <span className="text-emerald-700">
                  {executeResult.data?.likes_created ?? executeResult.data?.follows_created ?? 0} actions effectuees
                </span>
              ) : (
                <span className="text-rose-700">{executeResult.error}</span>
              )}
            </div>
          )}
        </div>

        {/* Actions */}
        <div className="flex gap-1">
          <button
            onClick={executeRule}
            disabled={loading}
            className="text-[10px] px-2 py-1 rounded bg-emerald-100 hover:bg-emerald-200 text-emerald-700 transition-colors disabled:opacity-50"
            title="Executer maintenant"
          >
            {loading ? "..." : "RUN"}
          </button>
          <button
            onClick={toggleRule}
            disabled={loading}
            className="text-[10px] px-2 py-1 rounded bg-neutral-100 hover:bg-neutral-200 transition-colors"
            title={rule.is_active ? "Desactiver" : "Activer"}
          >
            {rule.is_active ? "OFF" : "ON"}
          </button>
          <button
            onClick={deleteRule}
            disabled={loading}
            className="text-[10px] px-2 py-1 rounded bg-rose-100 hover:bg-rose-200 text-rose-700 transition-colors"
            title="Supprimer"
          >
            DEL
          </button>
        </div>
      </div>
    </Card>
  );
}

// ============================================================================
// Create Rule Modal
// ============================================================================

function CreateRuleModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    name: "",
    action_type: "like_function",
    ghost_count: 5,
    frequency_hours: 24,
    target_type: "popular",
    exclude_already: true,
    exclude_ghosts: true,
  });
  const [loading, setLoading] = useState(false);
  const authFetch = useAuthFetch();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      alert("Veuillez entrer un nom pour la regle");
      return;
    }
    setLoading(true);
    try {
      const config = {
        target_type: form.target_type,
      };
      if (form.action_type === "like_function") {
        config.exclude_already_liked = form.exclude_already;
      } else {
        config.exclude_ghosts = form.exclude_ghosts;
        config.exclude_already_followed = form.exclude_already;
      }

      await authFetch("/admin/ghost-accounts/rules/create", {
        method: "POST",
        json: {
          name: form.name,
          action_type: form.action_type,
          ghost_count: form.ghost_count,
          frequency_hours: form.frequency_hours,
          is_active: true,
          config,
        },
      });
      onCreated?.();
    } catch (e) {
      alert(e.message || "Erreur");
    }
    setLoading(false);
  };

  const targetTypeOptions =
    form.action_type === "like_function"
      ? [
          { value: "popular", label: "Fonctions populaires" },
          { value: "recent", label: "Fonctions recentes" },
          { value: "random", label: "Aleatoire" },
        ]
      : [
          { value: "creators", label: "Createurs de fonctions" },
          { value: "active", label: "Utilisateurs actifs" },
          { value: "random", label: "Aleatoire" },
        ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white rounded-2xl p-6 w-full max-w-md max-h-[90vh] overflow-auto">
        <h3 className="text-lg font-semibold mb-4">Creer une regle automatique</h3>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium mb-1">Nom de la regle</label>
            <Input
              placeholder="Ex: Liker les fonctions populaires"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Type d'action</label>
            <select
              className="w-full px-3 py-2 border rounded-lg text-sm"
              value={form.action_type}
              onChange={(e) =>
                setForm({
                  ...form,
                  action_type: e.target.value,
                  target_type: e.target.value === "like_function" ? "popular" : "creators",
                })
              }
            >
              <option value="like_function">Like une fonction</option>
              <option value="follow_user">Suivre un utilisateur</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium mb-1">Nombre de ghosts</label>
              <Input
                type="number"
                min={1}
                max={50}
                value={form.ghost_count}
                onChange={(e) => setForm({ ...form, ghost_count: parseInt(e.target.value) || 5 })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Frequence (heures)</label>
              <Input
                type="number"
                min={1}
                max={168}
                value={form.frequency_hours}
                onChange={(e) => setForm({ ...form, frequency_hours: parseInt(e.target.value) || 24 })}
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Cible</label>
            <select
              className="w-full px-3 py-2 border rounded-lg text-sm"
              value={form.target_type}
              onChange={(e) => setForm({ ...form, target_type: e.target.value })}
            >
              {targetTypeOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={form.exclude_already}
                onChange={(e) => setForm({ ...form, exclude_already: e.target.checked })}
                className="rounded"
              />
              {form.action_type === "like_function"
                ? "Exclure les fonctions deja likees"
                : "Exclure les utilisateurs deja suivis"}
            </label>
            {form.action_type === "follow_user" && (
              <label className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={form.exclude_ghosts}
                  onChange={(e) => setForm({ ...form, exclude_ghosts: e.target.checked })}
                  className="rounded"
                />
                Ne pas suivre d'autres ghosts
              </label>
            )}
          </div>

          <p className="text-[10px] text-neutral-500">
            La regle s'executera automatiquement selon la frequence definie.
            Vous pouvez aussi l'executer manuellement a tout moment.
          </p>

          <div className="flex gap-2">
            <Button type="button" variant="outline" onClick={onClose} className="flex-1">
              Annuler
            </Button>
            <Button type="submit" disabled={loading} className="flex-1">
              {loading ? "Creation..." : "Creer la regle"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ============================================================================
// Automations Tab
// ============================================================================

function GhostAutomationsTab() {
  const [showCreateModal, setShowCreateModal] = useState(false);
  const { data, loading, refetch } = useApi("/admin/ghost-accounts/automations/list?limit=50");
  const { data: actionTypes } = useApi("/admin/ghost-accounts/action-types");

  return (
    <div className="space-y-4">
      {/* Create button */}
      <div className="flex gap-2">
        <Button size="sm" onClick={() => setShowCreateModal(true)}>
          + Creer une automation
        </Button>
        <Button size="sm" variant="outline" onClick={() => refetch?.()}>
          Rafraichir
        </Button>
      </div>

      {/* Automations list */}
      <Section
        title="Automatisations"
        subtitle={`${data?.total || 0} automatisations configurees`}
      >
        {loading ? (
          <div className="space-y-2">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="h-16 rounded bg-neutral-100 animate-pulse" />
            ))}
          </div>
        ) : (
          <Table
            columns={[
              {
                key: "name",
                header: "Nom",
                render: (r) => (
                  <div>
                    <div className="font-medium text-xs">{r.name}</div>
                    <div className="text-[10px] text-neutral-500">{r.description || "—"}</div>
                  </div>
                ),
              },
              {
                key: "type",
                header: "Type",
                render: (r) => <Badge>{r.action_type}</Badge>,
              },
              {
                key: "status",
                header: "Statut",
                render: (r) => <StatusBadge status={r.is_active ? "success" : "failed"} />,
              },
              {
                key: "frequency",
                header: "Frequence",
                render: (r) => (
                  <span className="text-xs">
                    {r.frequency_minutes === 0
                      ? "Une fois"
                      : r.frequency_minutes < 60
                      ? `${r.frequency_minutes}min`
                      : `${Math.floor(r.frequency_minutes / 60)}h`}
                  </span>
                ),
              },
              {
                key: "ghosts",
                header: "Ghosts",
                render: (r) => <span className="text-xs">{r.ghost_count}</span>,
              },
              {
                key: "stats",
                header: "Stats",
                render: (r) => (
                  <div className="text-[10px]">
                    <span className="text-emerald-600">{r.successful_runs}</span>
                    {" / "}
                    <span className="text-rose-600">{r.failed_runs}</span>
                    {" / "}
                    <span>{r.total_runs}</span>
                  </div>
                ),
              },
              {
                key: "next",
                header: "Prochain run",
                render: (r) =>
                  r.next_run_at
                    ? new Date(r.next_run_at).toLocaleString("fr-FR", {
                        day: "2-digit",
                        month: "short",
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : "—",
              },
              {
                key: "controls",
                header: "",
                render: (r) => <AutomationActions automation={r} onUpdate={refetch} />,
              },
            ]}
            rows={data?.items || []}
            empty="Aucune automatisation."
          />
        )}
      </Section>

      {/* Action types reference */}
      <Section title="Types d'actions disponibles" subtitle="Reference des actions automatisables">
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {actionTypes?.action_types?.map((at) => (
            <Card key={at.id} hover={false} className="p-4">
              <div className="flex items-start gap-2">
                <Badge>{at.id}</Badge>
                <div className="flex-1">
                  <p className="text-xs font-medium">{at.name}</p>
                  <p className="text-[10px] text-neutral-500 mt-1">{at.description}</p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      </Section>

      {/* Create Modal */}
      {showCreateModal && (
        <CreateAutomationModal
          actionTypes={actionTypes?.action_types || []}
          onClose={() => setShowCreateModal(false)}
          onCreated={refetch}
        />
      )}
    </div>
  );
}

// ============================================================================
// Automation Actions
// ============================================================================

function AutomationActions({ automation, onUpdate }) {
  const [loading, setLoading] = useState(false);
  const authFetch = useAuthFetch();

  const toggle = async () => {
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/automations/${automation.id}/toggle`, {
        method: "POST",
      });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const deleteAutomation = async () => {
    if (!confirm("Supprimer cette automatisation ?")) return;
    setLoading(true);
    try {
      await authFetch(`/admin/ghost-accounts/automations/${automation.id}`, {
        method: "DELETE",
      });
      onUpdate?.();
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  return (
    <div className="flex gap-1">
      <button
        onClick={toggle}
        disabled={loading}
        className="text-[10px] px-2 py-1 rounded bg-neutral-100 hover:bg-neutral-200 transition-colors"
        title={automation.is_active ? "Desactiver" : "Activer"}
      >
        {automation.is_active ? "OFF" : "ON"}
      </button>
      <button
        onClick={deleteAutomation}
        disabled={loading}
        className="text-[10px] px-2 py-1 rounded bg-rose-100 hover:bg-rose-200 text-rose-700 transition-colors"
        title="Supprimer"
      >
        DEL
      </button>
    </div>
  );
}

// ============================================================================
// Create Automation Modal
// ============================================================================

function CreateAutomationModal({ actionTypes, onClose, onCreated }) {
  const [form, setForm] = useState({
    action_type: actionTypes[0]?.id || "like_function",
    name: "",
    description: "",
    frequency_minutes: 60,
    ghost_count: 1,
    randomize_delay_minutes: 15,
  });
  const [loading, setLoading] = useState(false);
  const authFetch = useAuthFetch();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      alert("Veuillez entrer un nom");
      return;
    }
    setLoading(true);
    try {
      await authFetch("/admin/ghost-accounts/automations/create", {
        method: "POST",
        json: form,
      });
      onCreated?.();
      onClose();
    } catch (e) {
      alert(e.message || "Erreur");
    }
    setLoading(false);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white rounded-2xl p-6 w-full max-w-md max-h-[90vh] overflow-auto">
        <h3 className="text-lg font-semibold mb-4">Creer une automatisation</h3>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium mb-1">Type d'action</label>
            <select
              className="w-full px-3 py-2 border rounded-lg text-sm"
              value={form.action_type}
              onChange={(e) => setForm({ ...form, action_type: e.target.value })}
            >
              {actionTypes.map((at) => (
                <option key={at.id} value={at.id}>
                  {at.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Nom</label>
            <Input
              placeholder="Ex: Liker les fonctions populaires"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Description</label>
            <textarea
              className="w-full px-3 py-2 border rounded-lg text-sm"
              rows={2}
              placeholder="Description optionnelle..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Frequence (minutes)</label>
            <Input
              type="number"
              min={0}
              max={10080}
              value={form.frequency_minutes}
              onChange={(e) => setForm({ ...form, frequency_minutes: parseInt(e.target.value) || 0 })}
            />
            <p className="text-[10px] text-neutral-500 mt-1">0 = une seule execution</p>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Nombre de ghosts</label>
            <Input
              type="number"
              min={1}
              max={20}
              value={form.ghost_count}
              onChange={(e) => setForm({ ...form, ghost_count: parseInt(e.target.value) || 1 })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Delai aleatoire (minutes)</label>
            <Input
              type="number"
              min={0}
              max={120}
              value={form.randomize_delay_minutes}
              onChange={(e) =>
                setForm({ ...form, randomize_delay_minutes: parseInt(e.target.value) || 0 })
              }
            />
            <p className="text-[10px] text-neutral-500 mt-1">
              Ajoute un delai aleatoire pour eviter les patterns
            </p>
          </div>

          <div className="flex gap-2">
            <Button type="button" variant="outline" onClick={onClose} className="flex-1">
              Annuler
            </Button>
            <Button type="submit" disabled={loading} className="flex-1">
              {loading ? "Creation..." : "Creer"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
