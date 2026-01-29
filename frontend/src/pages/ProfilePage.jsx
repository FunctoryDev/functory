// src/pages/ProfilePage.jsx
import React, { useEffect, useState, useRef } from "react";
import { useParams, useLocation, useNavigate, Link } from "react-router-dom";
import {
  Page, Button,
  useApi, apiFetch, useAuth, useToast, fmtInt, usePageProps,
} from "@/App";
import { backendURL } from "@/lib/config";
import { SEO, makeCanonical, computeRobotsFromPath } from "@/lib/seo";
import { motion, AnimatePresence, useInView, useMotionValue, animate } from "framer-motion";
import {
  MapPin, Link as LinkIcon, Users, Heart, Code2,
  ChevronRight, Sparkles, Grid3X3, Loader2
} from "lucide-react";

import IdentityCard from "./ProfileDetail/IdentityCard";
import AvatarModal from "./ProfileDetail/AvatarModal";
import { FunctionCard } from "./CatalogPage";

const PAGE_SIZE = 24;

/* -------------------- Animation Constants -------------------- */
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];
const isFirefox = typeof navigator !== 'undefined' && navigator.userAgent.toLowerCase().includes('firefox');

/* -------------------- Animated Counter -------------------- */
const AnimatedCounter = ({ value, duration = 1.5 }) => {
  const ref = useRef(null);
  const motionValue = useMotionValue(0);
  const [displayValue, setDisplayValue] = useState(0);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  useEffect(() => {
    if (isInView) {
      const controls = animate(motionValue, value, {
        duration,
        ease: EASE_OUT_EXPO,
        onUpdate: (latest) => setDisplayValue(Math.round(latest))
      });
      return controls.stop;
    }
  }, [isInView, value, duration, motionValue]);

  return <span ref={ref}>{fmtInt(displayValue)}</span>;
};

/* -------------------- Subtle Background -------------------- */
const SubtleBackground = () => (
  <div className="fixed inset-0 -z-10 overflow-hidden pointer-events-none">
    <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_50%_at_50%_-20%,rgba(0,0,0,0.02),transparent)]" />
    <motion.div
      animate={{ y: [0, -20, 0], opacity: [0.2, 0.3, 0.2] }}
      transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
      className="absolute top-20 left-[10%] w-[400px] h-[400px] rounded-full bg-gradient-to-br from-neutral-100 to-transparent blur-3xl"
    />
    <motion.div
      animate={{ y: [0, 15, 0], opacity: [0.15, 0.25, 0.15] }}
      transition={{ duration: 12, repeat: Infinity, ease: "easeInOut", delay: 3 }}
      className="absolute top-60 right-[5%] w-[300px] h-[300px] rounded-full bg-gradient-to-bl from-neutral-100 to-transparent blur-3xl"
    />
  </div>
);

/* -------------------- Stat Pill -------------------- */
const StatPill = ({ value, label, icon: Icon, index = 0 }) => {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 15 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.08, ease: EASE_OUT_EXPO }}
      className="flex items-center gap-3 px-5 py-3 bg-white rounded-2xl shadow-sm"
    >
      <div className="p-2 bg-neutral-100 rounded-xl">
        <Icon size={18} className="text-neutral-600" strokeWidth={1.5} />
      </div>
      <div>
        <div className="text-xl font-bold text-black tracking-tight">
          <AnimatedCounter value={value} />
        </div>
        <div className="text-[11px] font-medium text-neutral-500 uppercase tracking-wider">
          {label}
        </div>
      </div>
    </motion.div>
  );
};

/* -------------------- Helpers -------------------- */
function abbrPlus(n) {
  const v = Number(n) || 0;
  if (v >= 1e9) return (v / 1e9).toFixed(v < 10e9 ? 1 : 0) + "B+";
  if (v >= 1e6) return (v / 1e6).toFixed(v < 10e6 ? 1 : 0) + "M+";
  if (v >= 1e3) return (v / 1e3).toFixed(v < 10e3 ? 1 : 0) + "K+";
  return fmtInt(v);
}

function clampBio(bio, max = 140) {
  const s = String(bio ?? "").replace(/\s+/g, " ").trim();
  if (!s) return "";
  const clipped = s.length > max ? s.slice(0, max - 1) + "…" : s;
  return `"${clipped}"`;
}

/* -------------------- Main Component -------------------- */
export default function ProfilePage() {
  const { handle } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { me, jwt } = useAuth();
  const { push } = useToast();
  const pageProps = usePageProps();

  // SSR Profile
  const ssrProfile =
    pageProps?.profilePage && !pageProps.profilePage.notFound
      ? pageProps.profilePage.profile || null
      : null;

  const [profile, setProfile] = useState(ssrProfile);
  const [notFoundSSR] = useState(Boolean(pageProps?.profilePage?.notFound));

  // Initial values from SSR
  const initialFollowersCount = Number(ssrProfile?.followers_count || 0);
  const initialIsFollowing = !!ssrProfile?.is_following;
  const initialFnItems = Array.isArray(ssrProfile?.latest_functions) ? ssrProfile.latest_functions : [];
  const initialFnNextOffset = (() => {
    if (!ssrProfile) return null;
    const total = Number(ssrProfile.functions_count || 0);
    const len = initialFnItems.length;
    return len < total ? len : null;
  })();

  // API fetch
  const { data: fetchedProfile, loading: apiLoading, error, refetch } = useApi(
    handle ? `/profiles/handle/${encodeURIComponent(handle)}` : null
  );

  useEffect(() => {
    if (fetchedProfile) setProfile(fetchedProfile);
  }, [fetchedProfile]);

  const loading = apiLoading && !profile;
  const isOwner = !!(me && profile?.user_id && me.user_id === profile.user_id);
  const canEdit = !!(isOwner || me?.is_admin || profile?.can_edit);

  // State
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [avatarOpen, setAvatarOpen] = useState(false);
  const [avatarInitialFile, setAvatarInitialFile] = useState(null);

  const [draft, setDraft] = useState({
    display_name: "",
    bio: "",
    website_url: "",
    location: "",
    avatar_file_id: "",
    banner_file_id: "",
    username: "",
  });

  // Follow state
  const [isFollowing, setIsFollowing] = useState(initialIsFollowing);
  const [followersCount, setFollowersCount] = useState(initialFollowersCount);
  const [followBusy, setFollowBusy] = useState(false);

  // Functions list
  const [fnItems, setFnItems] = useState(initialFnItems);
  const [fnNextOffset, setFnNextOffset] = useState(initialFnNextOffset);
  const [fnLoading, setFnLoading] = useState(false);

  // Helpers
  function avatarUrlFromId(id) {
    if (!id) return null;
    return backendURL(`/files/${encodeURIComponent(id)}`);
  }

  useEffect(() => {
    if (!profile) return;
    setDraft({
      display_name: profile.display_name || "",
      bio: profile.bio || "",
      website_url: profile.website_url || "",
      location: profile.location || "",
      avatar_file_id: profile.avatar_file_id || "",
      banner_file_id: profile.banner_file_id || "",
      username: profile.username || "",
    });
    setFollowersCount(Number(profile.followers_count || 0));
    setIsFollowing(!!profile.is_following);
    const initial = Array.isArray(profile.latest_functions) ? profile.latest_functions : [];
    setFnItems(initial);
    const initialOffset = initial.length;
    const total = Number(profile.functions_count || 0);
    setFnNextOffset(initialOffset < total ? initialOffset : null);
  }, [profile?.user_id]);

  function buildPayload() {
    const clean = (s) => (s ?? "").toString().replace(/\s+/g, " ").trim() || "";
    return {
      display_name: clean(draft.display_name),
      bio: clean(draft.bio),
      website_url: clean(draft.website_url),
      location: clean(draft.location),
      avatar_file_id: clean(draft.avatar_file_id),
      banner_file_id: clean(draft.banner_file_id),
    };
  }

  async function onSave() {
    try {
      setSaving(true);
      const payload = buildPayload();
      const endpoint = isOwner && !me?.is_admin ? "/profiles/me" : `/profiles/${profile?.user_id}`;
      await apiFetch(endpoint, { method: "PATCH", jwt, json: payload });

      const normalizedUsername = (draft.username || "").toLowerCase().replace(/[^a-z0-9_]/g, "").slice(0, 20);
      const currentUsername = profile?.username || "";
      const usernameChanged = isOwner && normalizedUsername && normalizedUsername !== currentUsername;

      if (usernameChanged) {
        await apiFetch("/me/username", { method: "POST", jwt, json: { username: normalizedUsername } });
      }

      setEditing(false);

      if (usernameChanged) {
        window.location.href = `/u/${normalizedUsername}`;
      } else {
        await refetch?.();
      }
    } catch (e) {
      push(`Update failed: ${e?.data?.detail || e?.message || e}`, "error");
    } finally {
      setSaving(false);
    }
  }

  const toggleFollow = async () => {
    if (!jwt) { push("Please sign in to follow.", "error"); return; }
    try {
      setFollowBusy(true);
      const method = isFollowing ? "DELETE" : "POST";
      const res = await apiFetch(`/profiles/handle/${encodeURIComponent(handle)}/follow`, { method, jwt });
      setIsFollowing(!!res.following);
      if (typeof res.followers_count === "number") setFollowersCount(res.followers_count);
    } catch (e) {
      push(`Action failed: ${e?.message || e}`, "error");
    } finally {
      setFollowBusy(false);
    }
  };

  const onAvatarUploaded = async (fileId) => {
    const endpoint = isOwner && !me?.is_admin ? "/profiles/me" : `/profiles/${profile?.user_id}`;
    await apiFetch(endpoint, { method: "PATCH", jwt, json: { avatar_file_id: String(fileId || "") } });
    await refetch?.();
  };

  const onAvatarRemoved = async () => {
    const endpoint = isOwner && !me?.is_admin ? "/profiles/me" : `/profiles/${profile?.user_id}`;
    await apiFetch(endpoint, { method: "PATCH", jwt, json: { avatar_file_id: "" } });
    await refetch?.();
  };

  const loadMoreFunctions = async () => {
    if (fnNextOffset == null) return;
    try {
      setFnLoading(true);
      const url = `/profiles/handle/${encodeURIComponent(handle)}/functions?offset=${encodeURIComponent(fnNextOffset)}&limit=${PAGE_SIZE}`;
      const res = await apiFetch(url, { method: "GET" });
      const more = Array.isArray(res?.items) ? res.items : [];
      setFnItems((prev) => [...prev, ...more]);
      setFnNextOffset(res?.next_offset ?? null);
    } catch (e) {
      push(`Failed to load more: ${e?.message || e}`, "error");
    } finally {
      setFnLoading(false);
    }
  };

  const displayName = profile?.display_name || profile?.username || "User";
  const atHandle = profile?.username ? `@${profile.username}` : (profile?.user_id ? profile.user_id.slice(0, 8) : "");
  const avatarURL = avatarUrlFromId(profile?.avatar_file_id);
  const avatarHas = !!profile?.avatar_file_id;

  const isVerified = Boolean(
    profile?.verified ?? profile?.user_profile?.verified ?? profile?.profile?.verified ??
    profile?.prefs?.verified ?? profile?.prefs_json?.verified ?? profile?.prefsJson?.verified ??
    profile?.meta?.verified ?? profile?.flags?.verified
  );
  const verifiedReason = profile?.verified_reason ?? profile?.user_profile?.verified_reason ??
    profile?.profile?.verified_reason ?? profile?.prefs?.verified_reason ?? profile?.prefs_json?.verified_reason ??
    profile?.prefsJson?.verified_reason ?? profile?.meta?.verified_reason ?? profile?.flags?.verified_reason ?? null;

  // SEO
  const w = typeof window !== "undefined" ? window : null;
  const origin = w?.location?.origin || pageProps?.origin || "https://functory.dev";
  const canonical = makeCanonical(origin, location?.pathname || `/u/${encodeURIComponent(handle || "")}`, location?.search || "");
  const robots = computeRobotsFromPath(location?.pathname || "");
  const titleSEO = `${displayName}${atHandle ? ` (${atHandle})` : ""}`;
  const fCountNum = Number(profile?.functions_count || 0);
  const followersNum = Number(profile?.followers_count ?? followersCount ?? 0);
  const followingNum = Number(profile?.following_count || 0);
  const descriptionSEO = `${abbrPlus(followersNum)} followers · ${abbrPlus(followingNum)} following · ${abbrPlus(fCountNum)} ${fCountNum === 1 ? "function" : "functions"} · ${atHandle || displayName}: ${clampBio(profile?.bio)}`;
  const jsonLdProfile = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: displayName,
    url: canonical,
    image: avatarURL || undefined,
    description: profile?.bio || undefined,
    sameAs: profile?.website_url ? [profile.website_url] : undefined,
  };

  // Loading state
  if (loading) {
    return (
      <Page hideHeader fullBleed>
        <div className="min-h-screen bg-neutral-50">
          <SubtleBackground />
          <div className="max-w-7xl mx-auto px-5 sm:px-6 py-12">
            <div className="animate-pulse space-y-6">
              <div className="h-40 bg-white rounded-3xl" />
              <div className="flex gap-4">
                <div className="h-20 flex-1 bg-white rounded-2xl" />
                <div className="h-20 flex-1 bg-white rounded-2xl" />
                <div className="h-20 flex-1 bg-white rounded-2xl" />
              </div>
            </div>
          </div>
        </div>
      </Page>
    );
  }

  if (error) {
    return (
      <Page hideHeader fullBleed>
        <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="text-center p-8"
          >
            <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-amber-100 flex items-center justify-center">
              <Sparkles className="text-amber-600" size={28} />
            </div>
            <h2 className="text-xl font-bold text-black mb-2">Failed to load profile</h2>
            <p className="text-neutral-500 mb-6">Something went wrong.</p>
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => window.location.reload()}
              className="px-6 py-3 bg-black text-white rounded-full font-medium"
            >
              Try again
            </motion.button>
          </motion.div>
        </div>
      </Page>
    );
  }

  if (!profile && (notFoundSSR || !apiLoading)) {
    return (
      <Page hideHeader fullBleed>
        <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center p-8"
          >
            <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-neutral-200 flex items-center justify-center">
              <Users className="text-neutral-400" size={28} />
            </div>
            <h2 className="text-xl font-bold text-black mb-2">Profile not found</h2>
            <p className="text-neutral-500 mb-6">This user doesn't exist.</p>
            <Link to="/catalog">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="px-6 py-3 bg-black text-white rounded-full font-medium"
              >
                Explore catalog
              </motion.button>
            </Link>
          </motion.div>
        </div>
      </Page>
    );
  }

  return (
    <Page hideHeader fullBleed>
      <SEO
        title={titleSEO}
        description={descriptionSEO}
        canonical={canonical}
        robots={robots || "index,follow"}
        openGraph={{ type: "profile", title: titleSEO, description: descriptionSEO, url: canonical, siteName: "Functory", image: avatarURL || undefined }}
        twitter={{ card: "summary_large_image", title: titleSEO, description: descriptionSEO, image: avatarURL || undefined }}
        jsonLd={jsonLdProfile}
      />

      <div className="min-h-screen bg-neutral-50 selection:bg-black selection:text-white">
        <SubtleBackground />

        <div className="max-w-7xl mx-auto px-5 sm:px-6 py-8 md:py-12 relative z-10">
          {/* Identity Card */}
          <motion.div
            initial={{ opacity: 0, y: 25 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
          >
            <IdentityCard
              displayName={displayName}
              atHandle={atHandle}
              avatarURL={avatarURL}
              canEdit={canEdit}
              editing={editing}
              draft={draft}
              setDraft={setDraft}
              onAvatarOpen={(file) => { setAvatarInitialFile(file || null); setAvatarOpen(true); }}
              isOwner={isOwner}
              isFollowing={isFollowing}
              onToggleFollow={toggleFollow}
              followBusy={followBusy}
              onEdit={() => setEditing(true)}
              onCancel={() => { setEditing(false); refetch?.(); }}
              onSave={onSave}
              saving={saving}
              followersCount={followersCount}
              followingCount={profile.following_count || 0}
              functionsCount={profile.functions_count || 0}
              verified={isVerified}
              verifiedReason={verifiedReason}
              bio={profile?.bio}
              websiteUrl={profile?.website_url}
              locationText={profile?.location}
            />
          </motion.div>

          {/* Stats Row */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.15, ease: EASE_OUT_EXPO }}
            className="mt-6 flex flex-wrap gap-3"
          >
            <StatPill value={followersCount} label="Followers" icon={Users} index={0} />
            <StatPill value={profile.following_count || 0} label="Following" icon={Heart} index={1} />
            <StatPill value={profile.functions_count || 0} label="Functions" icon={Code2} index={2} />
          </motion.div>

          {/* Functions Section */}
          {Array.isArray(fnItems) && fnItems.length > 0 && (
            <motion.section
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.5, delay: 0.25 }}
              className="mt-12 md:mt-16"
            >
              {/* Section Header */}
              <motion.div
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
                className="flex items-center justify-between mb-6"
              >
                <div className="flex items-center gap-3">
                  <div className="p-2.5 bg-black rounded-xl text-white">
                    <Grid3X3 size={18} strokeWidth={1.5} />
                  </div>
                  <div>
                    <h2 className="text-xl md:text-2xl font-bold text-black tracking-tight">
                      Published Functions
                    </h2>
                    <p className="text-sm text-neutral-500">{fmtInt(profile.functions_count || 0)} total</p>
                  </div>
                </div>
              </motion.div>

              {/* Functions Grid - Same as Catalog */}
              <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {fnItems.map((f, i) => (
                  <motion.div
                    key={f.id}
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.4, delay: i * 0.03, ease: EASE_OUT_EXPO }}
                  >
                    <FunctionCard
                      item={{
                        id: f.id,
                        name: f.name,
                        description: f.description,
                        keywords: Array.isArray(f.keywords) ? f.keywords : [],
                        icon_url: f.icon_url || f.icon || null,
                        monetization: f.monetization || null,
                        rating_avg_all: f.rating_avg_all || 0,
                        rating_count_all: f.rating_count_all || 0,
                      }}
                      showFavoriteButton={!!me}
                    />
                  </motion.div>
                ))}
              </div>

              {/* Load More */}
              {fnNextOffset != null && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: 0.2 }}
                  className="flex justify-center mt-10"
                >
                  <motion.button
                    whileHover={{ scale: 1.02, y: -2 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={loadMoreFunctions}
                    disabled={fnLoading}
                    className="inline-flex items-center gap-2 px-8 py-3.5 bg-white rounded-full text-sm font-semibold text-black shadow-sm hover:shadow-md transition-all disabled:opacity-50"
                  >
                    {fnLoading ? (
                      <>
                        <Loader2 size={16} className="animate-spin" />
                        Loading...
                      </>
                    ) : (
                      <>
                        Load more
                        <ChevronRight size={16} />
                      </>
                    )}
                  </motion.button>
                </motion.div>
              )}
            </motion.section>
          )}

          {/* Empty state */}
          {(!fnItems || fnItems.length === 0) && !loading && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 }}
              className="mt-16 text-center py-20 px-8 bg-white rounded-3xl"
            >
              <motion.div
                animate={{ y: [0, -5, 0] }}
                transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
                className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-neutral-100 flex items-center justify-center"
              >
                <Code2 className="text-neutral-400" size={28} />
              </motion.div>
              <h3 className="text-lg font-semibold text-black mb-2">No functions yet</h3>
              <p className="text-neutral-500 max-w-sm mx-auto">
                {isOwner
                  ? "Start building your first function and share it with the world."
                  : "This user hasn't published any functions yet."}
              </p>
              {isOwner && (
                <Link to="/editor">
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    className="mt-6 px-6 py-3 bg-black text-white rounded-full font-medium"
                  >
                    Create your first function
                  </motion.button>
                </Link>
              )}
            </motion.div>
          )}
        </div>
      </div>

      {/* Avatar Modal */}
      <AvatarModal
        open={avatarOpen}
        initialHasAvatar={avatarHas}
        onClose={() => { setAvatarOpen(false); setAvatarInitialFile(null); }}
        onUploaded={onAvatarUploaded}
        onRemoved={onAvatarRemoved}
        jwt={jwt}
        userId={profile?.user_id}
        push={push}
        initialFile={avatarInitialFile}
      />
    </Page>
  );
}
