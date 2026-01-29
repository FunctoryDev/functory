// src/pages/ProfileDetail/DetailsAndLinks.jsx
import React from "react";
import { TinyLabel, KVRow } from "./atoms.jsx";
import { Input } from "@/App";

export default function DetailsAndLinks({
  editing,
  profile,
  draft,
  setDraft,
  linksArr,
  setLinkKey,
  setLinkVal,
  addLink,
  removeLink,
}) {
  return (
    <>
      {/* Details */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm p-5 space-y-3 md:col-span-1">
        <div className="text-sm font-semibold text-slate-900">Details</div>
        {!editing ? (
          <div className="space-y-2 text-sm">
            {profile.website_url && (
              <div>
                <TinyLabel>Website</TinyLabel>
                <a href={profile.website_url} className="text-sky-600 hover:underline break-all" target="_blank" rel="noreferrer">
                  {profile.website_url}
                </a>
              </div>
            )}
            {profile.location && (
              <div>
                <TinyLabel>Location</TinyLabel>
                <div className="text-slate-700">{profile.location}</div>
              </div>
            )}
            {!profile.website_url && !profile.location && (
              <div className="text-slate-500 italic">No details.</div>
            )}
          </div>
        ) : (
          <div className="space-y-3">
            <div>
              <TinyLabel>Website</TinyLabel>
              <Input
                value={draft.website_url}
                onChange={(e) => setDraft((d) => ({ ...d, website_url: e.target.value }))}
                placeholder="https://…"
              />
            </div>
            <div>
              <TinyLabel>Location</TinyLabel>
              <Input
                value={draft.location}
                onChange={(e) => setDraft((d) => ({ ...d, location: e.target.value }))}
                placeholder="City, Country"
              />
            </div>
          </div>
        )}
      </div>

      {/* Links */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm p-5 space-y-3 md:col-span-1">
        <div className="text-sm font-semibold text-slate-900">Links</div>
        {!editing ? (
          Object.keys(profile.links || {}).length ? (
            <div className="space-y-2 text-sm">
              {Object.entries(profile.links).map(([k, v]) => (
                <div key={k} className="flex justify-between items-center">
                  <div className="text-slate-500">{k}</div>
                  <a
                    href={/^https?:\/\//i.test(v) ? v : `https://${v}`}
                    target="_blank"
                    rel="noreferrer"
                    className="text-sky-600 hover:underline break-all"
                  >
                    {v}
                  </a>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-slate-500 text-sm italic">No links yet.</div>
          )
        ) : (
          <div className="space-y-2">
            {linksArr.map((row, i) => (
              <KVRow
                key={i}
                k={row.k}
                v={row.v}
                onChangeKey={(k) => setLinkKey(i, k)}
                onChangeVal={(v) => setLinkVal(i, v)}
                onRemove={() => removeLink(i)}
              />
            ))}
            <button
              onClick={addLink}
              className="rounded-full bg-white text-slate-800 border border-slate-200 px-3 py-1 text-sm"
            >
              + Add link
            </button>
          </div>
        )}
      </div>
    </>
  );
}
