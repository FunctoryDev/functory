// src/pages/ProfileDetail/IdentityCard.jsx
import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { AvatarCircle, VerifiedBadge } from "./atoms.jsx";
import { apiFetch } from "@/App";
import {
  MapPin, Link as LinkIcon, Edit3, X, Check, Camera,
  UserPlus, Loader2, BadgeCheck, ExternalLink
} from "lucide-react";

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

export default function IdentityCard({
  displayName,
  atHandle,
  avatarURL,
  canEdit,
  editing,
  draft,
  setDraft,
  onAvatarOpen,

  isOwner,
  isFollowing,
  onToggleFollow,
  followBusy = false,
  onEdit,
  onCancel,
  onSave,
  saving = false,

  followersCount = 0,
  followingCount = 0,
  functionsCount = 0,
  verified = false,
  verifiedReason = null,

  bio = "",
  websiteUrl = "",
  locationText = "",
}) {
  const [dragOver, setDragOver] = useState(false);
  const [avatarHover, setAvatarHover] = useState(false);

  // Username availability
  const [usernameChecking, setUsernameChecking] = useState(false);
  const [usernameAvail, setUsernameAvail] = useState(null);

  const normalizeUsername = (s = "") =>
    s.toLowerCase().replace(/[^a-z0-9_]/g, "").slice(0, 20);

  const usernameRx = /^[a-z0-9_]{3,20}$/;
  const draftUsernameNorm = normalizeUsername(draft?.username || "");
  const initialUsername = atHandle?.replace(/^@/, "") || "";
  const isUsernameSelf = draftUsernameNorm.length > 0 && draftUsernameNorm === initialUsername;
  const isUsernameError = !!draftUsernameNorm && (
    usernameAvail === "invalid" ||
    usernameAvail === "taken" ||
    usernameAvail === "reserved" ||
    usernameAvail === "too_short"
  );

  useEffect(() => {
    if (!editing) {
      setUsernameAvail(null);
      return;
    }
    if (!draftUsernameNorm) {
      setUsernameChecking(false);
      setUsernameAvail(null);
      return;
    }
    if (isUsernameSelf) {
      setUsernameChecking(false);
      setUsernameAvail("self");
      return;
    }
    if (!usernameRx.test(draftUsernameNorm)) {
      setUsernameChecking(false);
      setUsernameAvail("invalid");
      return;
    }

    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        setUsernameChecking(true);
        const res = await apiFetch(`/usernames/availability?username=${encodeURIComponent(draftUsernameNorm)}`);
        if (cancelled) return;
        setUsernameAvail(res?.available ? "available" : (res?.reason || "taken"));
      } catch {
        if (!cancelled) setUsernameAvail(null);
      } finally {
        if (!cancelled) setUsernameChecking(false);
      }
    }, 350);

    return () => { cancelled = true; clearTimeout(timer); };
  }, [draftUsernameNorm, editing, isUsernameSelf]);

  const handleAvatarClick = () => { if (canEdit) onAvatarOpen?.(); };
  const handleAvatarDrop = (e) => {
    e.preventDefault(); e.stopPropagation(); setDragOver(false);
    if (!canEdit) return;
    onAvatarOpen?.(e.dataTransfer?.files?.[0] || null);
  };

  const hasWebsite = !!String(websiteUrl || "").trim();
  const hasLocation = !!String(locationText || "").trim();
  const hasBio = !!String(bio || "").trim();
  const websiteHref = hasWebsite
    ? (/^https?:\/\//i.test(websiteUrl) ? websiteUrl : `https://${websiteUrl}`)
    : null;

  return (
    <motion.div
      layout
      className="bg-white rounded-3xl p-6 md:p-8 shadow-sm"
    >
      <div className="flex flex-col sm:flex-row sm:items-start gap-5 md:gap-6">
        {/* Avatar */}
        <motion.div
          whileHover={canEdit ? { scale: 1.02 } : {}}
          onHoverStart={() => setAvatarHover(true)}
          onHoverEnd={() => setAvatarHover(false)}
          onClick={handleAvatarClick}
          onDragOver={(e) => { e.preventDefault(); if (canEdit) setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleAvatarDrop}
          className={`relative shrink-0 ${canEdit ? 'cursor-pointer' : ''}`}
        >
          <motion.div
            animate={dragOver ? { scale: 1.05 } : { scale: 1 }}
            className="relative w-24 h-24 md:w-28 md:h-28 rounded-2xl overflow-hidden shadow-lg"
          >
            {avatarURL ? (
              <img src={avatarURL} alt="" className="w-full h-full object-cover" />
            ) : (
              <AvatarCircle name={displayName} size={112} />
            )}

            <AnimatePresence>
              {canEdit && avatarHover && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="absolute inset-0 bg-black/60 flex items-center justify-center"
                >
                  <Camera size={20} className="text-white" />
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>

          {verified && !editing && (
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ type: "spring", stiffness: 500, damping: 25 }}
              className="absolute -bottom-1 -right-1 p-1 bg-white rounded-full shadow"
            >
              <BadgeCheck size={18} className="text-black fill-black" />
            </motion.div>
          )}
        </motion.div>

        {/* Info */}
        <div className="flex-1 min-w-0">
          <AnimatePresence mode="wait">
            {!editing ? (
              <motion.div
                key="view"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <div className="flex items-center gap-2 flex-wrap">
                  <h1 className="text-2xl md:text-3xl font-bold text-black tracking-tight">
                    {displayName}
                  </h1>
                  {verified && <VerifiedBadge />}
                </div>
                <p className="text-base text-neutral-500 mt-0.5">{atHandle}</p>

                {hasBio && (
                  <p className="mt-4 text-sm md:text-base text-neutral-700 leading-relaxed max-w-2xl">
                    {bio}
                  </p>
                )}

                {(hasLocation || hasWebsite) && (
                  <div className="mt-4 flex flex-wrap items-center gap-4 text-sm">
                    {hasLocation && (
                      <span className="flex items-center gap-1.5 text-neutral-600">
                        <MapPin size={14} className="text-neutral-400" />
                        {locationText}
                      </span>
                    )}
                    {hasWebsite && (
                      <a
                        href={websiteHref}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center gap-1.5 text-black hover:text-neutral-600 transition-colors group"
                      >
                        <LinkIcon size={14} className="text-neutral-400" />
                        <span className="underline underline-offset-2 decoration-neutral-300">
                          {websiteUrl.replace(/^https?:\/\//, '').replace(/\/$/, '')}
                        </span>
                        <ExternalLink size={12} className="text-neutral-400 opacity-0 group-hover:opacity-100 transition-opacity" />
                      </a>
                    )}
                  </div>
                )}
              </motion.div>
            ) : (
              <motion.div
                key="edit"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="space-y-4"
              >
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400 mb-2">
                      Display name
                    </label>
                    <input
                      value={draft.display_name}
                      onChange={(e) => setDraft((d) => ({ ...d, display_name: e.target.value }))}
                      placeholder="Your name"
                      autoFocus
                      className="w-full px-4 py-3 bg-neutral-50 rounded-xl text-sm font-medium text-black placeholder:text-neutral-400 focus:outline-none focus:ring-2 focus:ring-black/10 transition-all"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400 mb-2">
                      Username
                    </label>
                    <div className="relative">
                      <span className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400">@</span>
                      <input
                        value={draft.username || ""}
                        onChange={(e) => setDraft((d) => ({ ...d, username: normalizeUsername(e.target.value) }))}
                        placeholder="username"
                        className={`w-full pl-8 pr-10 py-3 bg-neutral-50 rounded-xl text-sm font-medium text-black placeholder:text-neutral-400 focus:outline-none transition-all ${
                          isUsernameError
                            ? "ring-2 ring-red-200"
                            : usernameAvail === "available"
                            ? "ring-2 ring-green-200"
                            : "focus:ring-2 focus:ring-black/10"
                        }`}
                      />
                      <div className="absolute right-4 top-1/2 -translate-y-1/2">
                        {usernameChecking ? (
                          <Loader2 size={14} className="text-neutral-400 animate-spin" />
                        ) : isUsernameError ? (
                          <div className="w-4 h-4 rounded-full bg-red-500 flex items-center justify-center">
                            <X size={10} className="text-white" />
                          </div>
                        ) : usernameAvail === "available" ? (
                          <div className="w-4 h-4 rounded-full bg-green-500 flex items-center justify-center">
                            <Check size={10} className="text-white" />
                          </div>
                        ) : null}
                      </div>
                    </div>
                    {isUsernameError && (
                      <p className="mt-1.5 text-xs text-red-500 font-medium">
                        {usernameAvail === "taken" && "Already taken"}
                        {usernameAvail === "reserved" && "Reserved"}
                        {usernameAvail === "too_short" && "Min 3 characters"}
                        {usernameAvail === "invalid" && "a-z, 0-9, _ only (3-20)"}
                      </p>
                    )}
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400 mb-2">
                    Bio
                  </label>
                  <textarea
                    value={draft.bio}
                    onChange={(e) => setDraft((d) => ({ ...d, bio: e.target.value }))}
                    placeholder="Tell people who you are..."
                    rows={3}
                    className="w-full px-4 py-3 bg-neutral-50 rounded-xl text-sm text-black placeholder:text-neutral-400 focus:outline-none focus:ring-2 focus:ring-black/10 transition-all resize-none"
                  />
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400 mb-2">
                      Website
                    </label>
                    <div className="relative">
                      <LinkIcon size={14} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
                      <input
                        value={draft.website_url}
                        onChange={(e) => setDraft((d) => ({ ...d, website_url: e.target.value }))}
                        placeholder="https://yoursite.com"
                        className="w-full pl-10 pr-4 py-3 bg-neutral-50 rounded-xl text-sm font-medium text-black placeholder:text-neutral-400 focus:outline-none focus:ring-2 focus:ring-black/10 transition-all"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400 mb-2">
                      Location
                    </label>
                    <div className="relative">
                      <MapPin size={14} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
                      <input
                        value={draft.location}
                        onChange={(e) => setDraft((d) => ({ ...d, location: e.target.value }))}
                        placeholder="City, Country"
                        className="w-full pl-10 pr-4 py-3 bg-neutral-50 rounded-xl text-sm font-medium text-black placeholder:text-neutral-400 focus:outline-none focus:ring-2 focus:ring-black/10 transition-all"
                      />
                    </div>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Actions */}
        <div className="flex items-start gap-2 shrink-0 sm:ml-auto">
          <AnimatePresence mode="wait">
            {!editing ? (
              <motion.div
                key="view-actions"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex items-center gap-2"
              >
                {!isOwner && (
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={onToggleFollow}
                    disabled={followBusy}
                    className={`group inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-sm font-semibold transition-all ${
                      isFollowing
                        ? "bg-neutral-100 text-black hover:bg-red-50 hover:text-red-600"
                        : "bg-black text-white"
                    }`}
                  >
                    {followBusy ? (
                      <Loader2 size={16} className="animate-spin" />
                    ) : isFollowing ? (
                      <>
                        <span className="group-hover:hidden">Following</span>
                        <span className="hidden group-hover:inline">Unfollow</span>
                      </>
                    ) : (
                      <>
                        <UserPlus size={16} />
                        Follow
                      </>
                    )}
                  </motion.button>
                )}

                {canEdit && (
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={onEdit}
                    className="inline-flex items-center gap-2 px-5 py-2.5 bg-black text-white rounded-full text-sm font-semibold"
                  >
                    <Edit3 size={16} />
                    Edit
                  </motion.button>
                )}
              </motion.div>
            ) : (
              <motion.div
                key="edit-actions"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex items-center gap-2"
              >
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={onCancel}
                  className="px-5 py-2.5 bg-neutral-100 text-neutral-700 rounded-full text-sm font-medium hover:bg-neutral-200 transition-colors"
                >
                  Cancel
                </motion.button>
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={onSave}
                  disabled={saving || isUsernameError}
                  className="inline-flex items-center gap-2 px-5 py-2.5 bg-black text-white rounded-full text-sm font-semibold disabled:opacity-50"
                >
                  {saving ? (
                    <>
                      <Loader2 size={16} className="animate-spin" />
                      Saving...
                    </>
                  ) : (
                    <>
                      <Check size={16} />
                      Save
                    </>
                  )}
                </motion.button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}
