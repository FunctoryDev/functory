// src/pages/admin/sections/AdminFunctoryScoutingSection.jsx
import React, { useState, useEffect, useCallback } from "react";
import { Section, Card, Badge, MetricCard } from "../AdminUI";

const API_BASE = import.meta.env.VITE_BLOGS_API_BASE || "http://localhost:8765";
const API_TOKEN = import.meta.env.VITE_BLOGS_API_TOKEN || "A8Ov5EP15xLa2umjY5qcyszvfgbQX48XszHskYjjJxImT1ggKhysyCbAgQZA0s";

// Profile config
const PROFILES = {
  ml_ai_dev: { label: "ML/AI Dev", color: "purple" },
  hpc_simulation: { label: "HPC/Simulation", color: "blue" },
  viral_project: { label: "Viral Project", color: "emerald" },
  researcher_phd: { label: "Researcher/PhD", color: "orange" },
};

// Status config
const STATUSES = {
  discovered: { label: "Discovered", color: "gray" },
  qualified: { label: "Qualified", color: "blue" },
  contacted: { label: "Contacted", color: "amber" },
  responded: { label: "Responded", color: "emerald" },
  converted: { label: "Converted", color: "green" },
  rejected: { label: "Rejected", color: "red" },
};

function ProfileBadge({ profile }) {
  if (!profile) return null;
  const config = PROFILES[profile] || { label: profile, color: "gray" };
  return <Badge color={config.color}>{config.label}</Badge>;
}

function StatusBadge({ status }) {
  const config = STATUSES[status] || { label: status, color: "gray" };
  return <Badge color={config.color}>{config.label}</Badge>;
}

function ScoreBadge({ score }) {
  let color = "gray";
  let label = "Backlog";
  if (score >= 8) {
    color = "emerald";
    label = "Priority";
  } else if (score >= 5) {
    color = "blue";
    label = "Opportun.";
  }
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold bg-${color}-100 text-${color}-700`}>
      {score.toFixed(1)}/12 ({label})
    </span>
  );
}

function ProspectCard({ prospect, onStatusChange }) {
  const [updating, setUpdating] = useState(false);

  const handleStatusChange = async (newStatus) => {
    setUpdating(true);
    await onStatusChange(prospect.github_username, newStatus);
    setUpdating(false);
  };

  return (
    <div className="border border-neutral-200 rounded-lg p-4 hover:bg-neutral-50 transition-colors">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <a
              href={prospect.github_url}
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-black hover:text-blue-600 transition-colors"
            >
              @{prospect.github_username}
            </a>
            <StatusBadge status={prospect.status} />
          </div>
          {prospect.name && (
            <p className="text-sm text-neutral-600">{prospect.name}</p>
          )}
          {prospect.bio && (
            <p className="text-sm text-neutral-500 line-clamp-2 mt-1">
              {prospect.bio}
            </p>
          )}
          <div className="flex items-center gap-2 mt-2 flex-wrap">
            <ProfileBadge profile={prospect.profile_type} />
            {prospect.best_repo && (
              <span className="text-xs text-neutral-500">
                Best: {prospect.best_repo}
              </span>
            )}
          </div>
          {/* Score breakdown */}
          <div className="flex items-center gap-3 mt-2 text-xs text-neutral-500">
            <span>Compute: {prospect.compute_score?.toFixed(1)}/3</span>
            <span>Friction: {prospect.friction_score?.toFixed(1)}/3</span>
            <span>Visibility: {prospect.visibility_score?.toFixed(1)}/2</span>
            <span>Adoption: {prospect.adoption_score?.toFixed(1)}/2</span>
            <span>Monetization: {prospect.monetization_score?.toFixed(1)}/2</span>
          </div>
        </div>
        <div className="flex flex-col items-end gap-2">
          <ScoreBadge score={prospect.functory_fit_score} />
          <div className="flex gap-1">
            <select
              value={prospect.status}
              onChange={(e) => handleStatusChange(e.target.value)}
              disabled={updating}
              className="text-xs px-2 py-1 border border-neutral-200 rounded"
            >
              {Object.entries(STATUSES).map(([key, { label }]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>
    </div>
  );
}

export function AdminFunctoryScoutingSection() {
  const [stats, setStats] = useState(null);
  const [prospects, setProspects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [scanning, setScanning] = useState(false);

  // Filters
  const [category, setCategory] = useState("");
  const [profileType, setProfileType] = useState("");
  const [status, setStatus] = useState("");

  const fetchData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const headers = {
        Authorization: `Bearer ${API_TOKEN}`,
        "Content-Type": "application/json",
      };

      // Fetch stats
      const statsRes = await fetch(`${API_BASE}/functory-scouting/stats`, {
        headers,
      });
      if (statsRes.ok) {
        setStats(await statsRes.json());
      }

      // Fetch prospects
      const params = new URLSearchParams();
      if (category) params.set("category", category);
      if (profileType) params.set("profile_type", profileType);
      if (status) params.set("status", status);
      params.set("limit", "50");

      const prospectsRes = await fetch(
        `${API_BASE}/functory-scouting/prospects?${params}`,
        { headers }
      );
      if (prospectsRes.ok) {
        const data = await prospectsRes.json();
        setProspects(data);
      }
    } catch (err) {
      console.error("Error fetching data:", err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [category, profileType, status]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleScan = async (deep = true) => {
    try {
      setScanning(true);
      const headers = {
        Authorization: `Bearer ${API_TOKEN}`,
        "Content-Type": "application/json",
      };
      await fetch(`${API_BASE}/functory-scouting/scan?deep=${deep}`, {
        method: "POST",
        headers,
      });
      // Refresh after scan
      setTimeout(fetchData, 3000);
    } catch (err) {
      console.error("Error scanning:", err);
    } finally {
      setScanning(false);
    }
  };

  const handleStatusChange = async (username, newStatus) => {
    try {
      const headers = {
        Authorization: `Bearer ${API_TOKEN}`,
        "Content-Type": "application/json",
      };
      await fetch(
        `${API_BASE}/functory-scouting/prospects/${username}/status?status=${newStatus}`,
        { method: "PUT", headers }
      );
      fetchData();
    } catch (err) {
      console.error("Error updating status:", err);
    }
  };

  return (
    <Section
      title="Functory Scouting"
      subtitle="Identify developers with compute-intensive code"
    >
      {error && (
        <Card className="bg-red-50 border-red-200 mb-4">
          <p className="text-red-700">Error: {error}</p>
        </Card>
      )}

      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4 mb-6">
          <MetricCard
            label="Total Prospects"
            value={stats.prospects?.total || 0}
          />
          <MetricCard
            label="Priority (8-12)"
            value={stats.prospects?.priority || 0}
            hint="Score 8+"
          />
          <MetricCard
            label="Opportunistic"
            value={stats.prospects?.opportunistic || 0}
            hint="Score 5-7"
          />
          <MetricCard
            label="Contacted"
            value={stats.prospects?.contacted || 0}
          />
          <MetricCard
            label="Converted"
            value={stats.prospects?.converted || 0}
            hint="Success"
          />
          <MetricCard
            label="Repos Analyzed"
            value={stats.repos?.total || 0}
          />
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-4 mb-6">
        <button
          onClick={() => handleScan(false)}
          disabled={scanning}
          className="px-4 py-2 text-sm font-medium bg-neutral-100 hover:bg-neutral-200 rounded-lg transition-colors"
        >
          Quick Scan
        </button>
        <button
          onClick={() => handleScan(true)}
          disabled={scanning}
          className="px-4 py-2 text-sm font-medium bg-violet-600 text-white hover:bg-violet-700 rounded-lg transition-colors"
        >
          {scanning ? "Scanning..." : "Deep Scan"}
        </button>
        <button
          onClick={fetchData}
          disabled={loading}
          className="px-4 py-2 text-sm font-medium bg-neutral-100 hover:bg-neutral-200 rounded-lg transition-colors"
        >
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-4 mb-6">
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-3 py-2 text-sm border border-neutral-200 rounded-lg"
        >
          <option value="">All Categories</option>
          <option value="priority">Priority (8-12)</option>
          <option value="opportunistic">Opportunistic (5-7)</option>
          <option value="backlog">Backlog (0-4)</option>
        </select>

        <select
          value={profileType}
          onChange={(e) => setProfileType(e.target.value)}
          className="px-3 py-2 text-sm border border-neutral-200 rounded-lg"
        >
          <option value="">All Profiles</option>
          {Object.entries(PROFILES).map(([key, { label }]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>

        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="px-3 py-2 text-sm border border-neutral-200 rounded-lg"
        >
          <option value="">All Statuses</option>
          {Object.entries(STATUSES).map(([key, { label }]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {/* Prospects list */}
      <div className="space-y-3">
        {loading ? (
          <div className="text-center py-8 text-neutral-500">Loading...</div>
        ) : prospects.length === 0 ? (
          <Card>
            <div className="text-center py-8 text-neutral-500">
              No prospects found. Run a scan to discover developers!
            </div>
          </Card>
        ) : (
          prospects.map((prospect) => (
            <ProspectCard
              key={prospect.id}
              prospect={prospect}
              onStatusChange={handleStatusChange}
            />
          ))
        )}
      </div>

      {/* Scoring Guide */}
      <Card className="mt-6">
        <h4 className="font-semibold text-black mb-3">
          Functory Fit Score Guide (0-12)
        </h4>
        <div className="grid grid-cols-5 gap-3 text-xs">
          <div className="p-2 bg-purple-50 rounded">
            <div className="font-semibold text-purple-700">Compute +3</div>
            <div className="text-purple-600">PyTorch, GPU, ML models</div>
          </div>
          <div className="p-2 bg-blue-50 rounded">
            <div className="font-semibold text-blue-700">Friction +3</div>
            <div className="text-blue-600">Complex deps, Docker</div>
          </div>
          <div className="p-2 bg-amber-50 rounded">
            <div className="font-semibold text-amber-700">Visibility +2</div>
            <div className="text-amber-600">Trending, HF Space</div>
          </div>
          <div className="p-2 bg-pink-50 rounded">
            <div className="font-semibold text-pink-700">Adoption +2</div>
            <div className="text-pink-600">Colab, pretrained</div>
          </div>
          <div className="p-2 bg-emerald-50 rounded">
            <div className="font-semibold text-emerald-700">Monetization +2</div>
            <div className="text-emerald-600">Sponsors, pro version</div>
          </div>
        </div>
        <div className="flex gap-3 mt-3 text-xs">
          <span className="px-2 py-1 bg-emerald-100 text-emerald-700 rounded font-medium">
            8-12: Priority
          </span>
          <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded font-medium">
            5-7: Opportunistic
          </span>
          <span className="px-2 py-1 bg-neutral-100 text-neutral-600 rounded font-medium">
            0-4: Backlog
          </span>
        </div>
      </Card>
    </Section>
  );
}
