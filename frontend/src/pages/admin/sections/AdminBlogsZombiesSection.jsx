// src/pages/admin/sections/AdminBlogsZombiesSection.jsx
import React, { useState, useEffect, useCallback } from "react";
import { Section, Table, Badge, StatusBadge, Card, MetricCard } from "../AdminUI";
import { Button } from "@/App";
import { useAuth, cls } from "@/app-ctx";

// Configuration de l'API blogs-zombies
// En prod, utiliser la vraie URL du serveur blogs-zombies
const BLOGS_API_BASE = import.meta.env.VITE_BLOGS_API_BASE || "http://localhost:8765";
const BLOGS_API_TOKEN = import.meta.env.VITE_BLOGS_API_TOKEN || "";

async function blogsApiFetch(path, { method = "GET", json, token } = {}) {
  const headers = {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${token || BLOGS_API_TOKEN}`,
  };
  const url = `${BLOGS_API_BASE}${path}`;
  const res = await fetch(url, {
    method,
    headers,
    body: json ? JSON.stringify(json) : undefined,
  });
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const msg = data?.detail || data?.message || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

function BlogStatusBadge({ status }) {
  const s = String(status || "").toLowerCase();
  let tone = "bg-neutral-100 text-neutral-700 ring-neutral-200";
  if (s === "active") tone = "bg-emerald-100 text-emerald-700 ring-emerald-200";
  else if (s === "pending_setup") tone = "bg-amber-100 text-amber-700 ring-amber-200";
  else if (s === "paused") tone = "bg-sky-100 text-sky-700 ring-sky-200";
  else if (s === "archived") tone = "bg-rose-100 text-rose-700 ring-rose-200";
  return (
    <span className={cls("inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide ring-1", tone)}>
      {status}
    </span>
  );
}

function BlogCard({ blog, isSelected, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cls(
        "w-full text-left p-4 rounded-xl border transition-all",
        isSelected
          ? "border-slate-900 bg-slate-50 shadow-md"
          : "border-neutral-200 bg-white hover:border-neutral-300 hover:shadow-sm"
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="font-medium text-sm truncate">{blog.title}</div>
          <div className="text-xs text-neutral-500 truncate">{blog.domain}</div>
        </div>
        <BlogStatusBadge status={blog.status} />
      </div>
      <div className="mt-2 text-xs text-neutral-600 line-clamp-1">
        {blog.tagline || blog.topic}
      </div>
      <div className="mt-2 flex items-center gap-3 text-[11px] text-neutral-500">
        <span>{blog.posts_count || 0} posts</span>
        <span>{blog.language?.toUpperCase() || "EN"}</span>
      </div>
    </button>
  );
}

function BlogDetailPanel({ blog, onPublish, onRefresh }) {
  const [activeTab, setActiveTab] = useState("overview");
  const [articleJson, setArticleJson] = useState("");
  const [publishStatus, setPublishStatus] = useState(null);
  const [publishing, setPublishing] = useState(false);

  if (!blog) {
    return (
      <Card hover={false} className="h-full flex items-center justify-center">
        <p className="text-neutral-500 text-sm">Select a blog to view details</p>
      </Card>
    );
  }

  const handlePublish = async () => {
    setPublishStatus(null);
    let parsed;
    try {
      parsed = JSON.parse(articleJson || "{}");
    } catch (err) {
      setPublishStatus({ kind: "error", message: `Invalid JSON: ${err.message}` });
      return;
    }

    setPublishing(true);
    try {
      const result = await blogsApiFetch(`/publish/${blog.domain}`, {
        method: "POST",
        json: parsed,
      });
      setPublishStatus({
        kind: "success",
        message: `Article published! ID: ${result.post_id}, URL: ${result.url}`,
      });
      onRefresh?.();
    } catch (err) {
      setPublishStatus({ kind: "error", message: err.message });
    } finally {
      setPublishing(false);
    }
  };

  const tabs = [
    { id: "overview", label: "Overview" },
    { id: "editorial", label: "Editorial Context" },
    { id: "publish", label: "Publish Article" },
  ];

  return (
    <Card hover={false} className="h-full overflow-hidden flex flex-col">
      {/* Header */}
      <div className="border-b border-neutral-100 pb-4 mb-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h3 className="text-lg font-semibold">{blog.title}</h3>
            <p className="text-sm text-neutral-500">{blog.domain}</p>
          </div>
          <BlogStatusBadge status={blog.status} />
        </div>
        {blog.tagline && (
          <p className="mt-2 text-sm text-neutral-600 italic">"{blog.tagline}"</p>
        )}
      </div>

      {/* Tabs */}
      <div className="flex gap-1 mb-4">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={cls(
              "px-3 py-1.5 text-xs font-medium rounded-lg transition-colors",
              activeTab === tab.id
                ? "bg-slate-900 text-white"
                : "bg-neutral-100 text-neutral-700 hover:bg-neutral-200"
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-auto">
        {activeTab === "overview" && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 rounded-lg bg-neutral-50">
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide">Topic</p>
                <p className="text-sm font-medium">{blog.topic}</p>
              </div>
              <div className="p-3 rounded-lg bg-neutral-50">
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide">Language</p>
                <p className="text-sm font-medium">{blog.language?.toUpperCase() || "EN"}</p>
              </div>
              <div className="p-3 rounded-lg bg-neutral-50">
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide">Posts</p>
                <p className="text-sm font-medium">{blog.posts_count || 0}</p>
              </div>
              <div className="p-3 rounded-lg bg-neutral-50">
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide">Last Publish</p>
                <p className="text-sm font-medium">
                  {blog.last_publish ? new Date(blog.last_publish).toLocaleDateString() : "Never"}
                </p>
              </div>
            </div>

            {blog.target_audience && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-2">Target Audience</p>
                <div className="flex flex-wrap gap-1">
                  {blog.target_audience.map((a, i) => (
                    <span key={i} className="px-2 py-1 text-xs bg-neutral-100 rounded-full">
                      {a}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {blog.tone && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-1">Tone</p>
                <p className="text-sm text-neutral-700">{blog.tone}</p>
              </div>
            )}

            {blog.description && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-1">Description</p>
                <p className="text-sm text-neutral-700 whitespace-pre-wrap">{blog.description}</p>
              </div>
            )}

            {blog.article_formats && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-2">Article Formats</p>
                <div className="space-y-2">
                  {blog.article_formats.map((fmt, i) => (
                    <div key={i} className="p-2 bg-neutral-50 rounded-lg">
                      <p className="text-sm font-medium">{fmt.name}</p>
                      <p className="text-xs text-neutral-600">{fmt.description}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === "editorial" && (
          <div className="space-y-4">
            {blog.content_guidelines && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-1">Content Guidelines</p>
                <p className="text-sm text-neutral-700 whitespace-pre-wrap bg-neutral-50 p-3 rounded-lg">
                  {blog.content_guidelines}
                </p>
              </div>
            )}

            {blog.sources_inspiration && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-2">Sources of Inspiration</p>
                <ul className="list-disc list-inside space-y-1">
                  {blog.sources_inspiration.map((s, i) => (
                    <li key={i} className="text-sm text-neutral-700">{s}</li>
                  ))}
                </ul>
              </div>
            )}

            {blog.cta_standard && (
              <div>
                <p className="text-[11px] text-neutral-500 uppercase tracking-wide mb-1">Standard CTA</p>
                <p className="text-sm text-neutral-700 whitespace-pre-wrap bg-emerald-50 p-3 rounded-lg border border-emerald-200">
                  {blog.cta_standard}
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === "publish" && (
          <div className="space-y-4">
            <div className="text-xs text-neutral-600 space-y-1">
              <p>Paste article JSON to publish. Expected format:</p>
              <pre className="bg-neutral-100 p-2 rounded text-[11px] overflow-x-auto">
{`{
  "title": "Article Title",
  "slug": "article-slug",
  "content_html": "<p>HTML content...</p>",
  "meta_title": "SEO Title (optional)",
  "meta_description": "SEO description (optional)",
  "category": "Category Name (optional)",
  "tags": ["tag1", "tag2"],
  "status": "publish" // or "draft"
}`}
              </pre>
            </div>

            <textarea
              className="h-48 w-full rounded-xl border border-neutral-200 bg-white px-3 py-2 text-sm font-mono"
              placeholder='{"title": "...", "slug": "...", "content_html": "..."}'
              value={articleJson}
              onChange={(e) => setArticleJson(e.target.value)}
            />

            <Button
              size="sm"
              onClick={handlePublish}
              disabled={publishing || blog.status !== "active"}
            >
              {publishing ? "Publishing..." : "Publish Article"}
            </Button>

            {blog.status !== "active" && (
              <p className="text-xs text-amber-600">
                Blog must be active to publish. Current status: {blog.status}
              </p>
            )}

            {publishStatus && (
              <div
                className={cls(
                  "rounded-lg px-3 py-2 text-sm",
                  publishStatus.kind === "success"
                    ? "border border-emerald-100 bg-emerald-50 text-emerald-700"
                    : "border border-rose-100 bg-rose-50 text-rose-700"
                )}
              >
                {publishStatus.message}
              </div>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}

export function AdminBlogsZombiesSection() {
  const [blogs, setBlogs] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedDomain, setSelectedDomain] = useState(null);
  const [selectedBlog, setSelectedBlog] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const fetchBlogs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [blogsRes, statsRes] = await Promise.all([
        blogsApiFetch("/blogs"),
        blogsApiFetch("/stats"),
      ]);
      setBlogs(blogsRes.blogs || []);
      setStats(statsRes);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchBlogDetail = useCallback(async (domain) => {
    if (!domain) {
      setSelectedBlog(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const detail = await blogsApiFetch(`/blogs/${domain}`);
      setSelectedBlog(detail);
    } catch (err) {
      console.error("Failed to fetch blog detail:", err);
      setSelectedBlog(null);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    fetchBlogs();
  }, [fetchBlogs]);

  useEffect(() => {
    fetchBlogDetail(selectedDomain);
  }, [selectedDomain, fetchBlogDetail]);

  const handleRefresh = () => {
    fetchBlogs();
    if (selectedDomain) {
      fetchBlogDetail(selectedDomain);
    }
  };

  if (error) {
    return (
      <Section
        title="Blogs Zombies"
        subtitle="Manage WordPress blogs for Functory content marketing"
      >
        <div className="rounded-lg border border-rose-100 bg-rose-50 px-4 py-3 text-rose-700">
          <p className="font-medium">Failed to connect to blogs-zombies API</p>
          <p className="text-sm mt-1">{error}</p>
          <p className="text-xs mt-2 text-rose-600">
            Make sure the blogs-zombies API is running on {BLOGS_API_BASE}
          </p>
          <Button size="sm" className="mt-3" onClick={fetchBlogs}>
            Retry
          </Button>
        </div>
      </Section>
    );
  }

  return (
    <div className="space-y-6">
      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-3 gap-4">
          <MetricCard label="Total Blogs" value={stats.total_blogs} />
          <MetricCard label="Active Blogs" value={stats.active_blogs} />
          <MetricCard label="Total Posts" value={stats.total_posts} />
        </div>
      )}

      {/* Main Section */}
      <Section
        title="Blogs Zombies"
        subtitle="Manage WordPress blogs for Functory content marketing"
        actions={
          <Button size="sm" onClick={handleRefresh} disabled={loading}>
            {loading ? "Loading..." : "Refresh"}
          </Button>
        }
      >
        {loading ? (
          <div className="flex items-center justify-center py-12">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-300 border-t-slate-800" />
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[280px,minmax(0,1fr)]">
            {/* Blog List */}
            <div className="space-y-2 max-h-[600px] overflow-y-auto pr-2">
              {blogs.map((blog) => (
                <BlogCard
                  key={blog.domain}
                  blog={blog}
                  isSelected={selectedDomain === blog.domain}
                  onClick={() => setSelectedDomain(blog.domain)}
                />
              ))}
              {blogs.length === 0 && (
                <p className="text-sm text-neutral-500 text-center py-4">
                  No blogs configured yet.
                </p>
              )}
            </div>

            {/* Blog Detail */}
            <div className="min-h-[400px]">
              {loadingDetail ? (
                <Card hover={false} className="h-full flex items-center justify-center">
                  <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-800" />
                </Card>
              ) : (
                <BlogDetailPanel
                  blog={selectedBlog}
                  onRefresh={handleRefresh}
                />
              )}
            </div>
          </div>
        )}
      </Section>

      {/* API Info */}
      <Card hover={false} className="p-4">
        <p className="text-[11px] uppercase tracking-wide text-neutral-500 mb-2">API Endpoints</p>
        <div className="text-xs font-mono space-y-1 text-neutral-600">
          <p>GET {BLOGS_API_BASE}/blogs - List all blogs</p>
          <p>GET {BLOGS_API_BASE}/blogs/:domain - Get blog details</p>
          <p>GET {BLOGS_API_BASE}/blogs/:domain/editorial-context - Get editorial prompt</p>
          <p>POST {BLOGS_API_BASE}/publish/:domain - Publish article</p>
        </div>
      </Card>
    </div>
  );
}
