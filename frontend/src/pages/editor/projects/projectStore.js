// src/pages/editor/projects/projectStore.js
import { boilerplate, sanitizeName } from "../fileUtils";

export const WS_PROJECTS_INDEX = "ws_projects_index";         // [{id,name,kind,createdAt,updatedAt}]
export const WS_ACTIVE_PROJECT_ID = "ws_active_project_id";    // string

export const keySaved  = (id) => `ws_${id}_saved`;   // { [path]: { content, lang, updatedAt } }
export const keyDrafts = (id) => `ws_${id}_drafts`;  // { [path]: string }
export const keyTabs   = (id) => `ws_${id}_tabs`;    // string[]
export const keyActive = (id) => `ws_${id}_active`;  // string
export const keyMeta   = (id) => `ws_${id}_meta`;    // { python, requirements[], reqPanelOpen }

const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

export function listProjects() { return lsGet(WS_PROJECTS_INDEX, []); }
export function setProjects(list) { lsSet(WS_PROJECTS_INDEX, list); }
export function getActiveProjectId() { return lsGet(WS_ACTIVE_PROJECT_ID, ""); }
export function setActiveProjectId(id) { lsSet(WS_ACTIVE_PROJECT_ID, id || ""); }

function uid() { return Math.random().toString(36).slice(2, 10); }

export function createProject({ name, kind = "multi" } = {}) {
  const id = uid();
  const now = new Date().toISOString(); // define before use

  const proj = {
    id,
    name: sanitizeName(name) || `Project-${id}`,
    kind: (kind === "single" ? "single" : "multi"),
    createdAt: now,
    updatedAt: now,
  };

  // Bootstrap: always start with a saved main.py
  const path = "main.py";
  const content = boilerplate("python");
  const initialSaved = { [path]: { content, lang: "python", updatedAt: now } };
  lsSet(keySaved(id), initialSaved);
  lsSet(keyDrafts(id), {});
  lsSet(keyTabs(id), [path]);
  lsSet(keyActive(id), path);

  // Requirements meta — open by default for all projects; use 3-point Python version
  const initialMeta = {
    python: "3.11.7",
    requirements: [],
    reqPanelOpen: true,
    // reqUI est optionnel, rempli à la volée par le panneau (hints/valid)
    // reqUI: { hints: {...}, valid: {...} }
  };
  lsSet(keyMeta(id), initialMeta);

  const all = listProjects();
  setProjects([proj, ...all]);
  setActiveProjectId(id);
  return proj;
}

export function deleteProject(id) {
  const all = listProjects().filter(p => p.id !== id);
  setProjects(all);
  try {
    localStorage.removeItem(keySaved(id));
    localStorage.removeItem(keyDrafts(id));
    localStorage.removeItem(keyTabs(id));
    localStorage.removeItem(keyActive(id));
    localStorage.removeItem(keyMeta(id));
  } catch {}
  if (getActiveProjectId() === id) setActiveProjectId(all[0]?.id || "");
}

export function renameProject(id, newName) {
  const all = listProjects().map(p =>
    p.id === id
      ? { ...p, name: sanitizeName(newName) || p.name, updatedAt: new Date().toISOString() }
      : p
  );
  setProjects(all);
}

export function loadProjectState(id) {
  return {
    saved:  lsGet(keySaved(id),  {}),
    drafts: lsGet(keyDrafts(id), {}),
    tabs:   lsGet(keyTabs(id),   []),
    active: lsGet(keyActive(id), ""),
  };
}

export function saveProjectState(id, { saved, drafts, tabs, active }) {
  if (saved  !== undefined) lsSet(keySaved(id),  saved);
  if (drafts !== undefined) lsSet(keyDrafts(id), drafts);
  if (tabs   !== undefined) lsSet(keyTabs(id),   tabs);
  if (active !== undefined) lsSet(keyActive(id), active);
  const all = listProjects().map(p => p.id === id ? { ...p, updatedAt: new Date().toISOString() } : p);
  setProjects(all);
}

// ===== META (Requirements) =====
export function getProjectMeta(id) {
  const meta = lsGet(keyMeta(id), null);
  if (meta && Array.isArray(meta.requirements)) {
    // Normalisation douce de reqUI (si présent)
    if (meta.reqUI && typeof meta.reqUI === "object") {
      meta.reqUI.hints = meta.reqUI.hints || { python: null, pkgs: {} };
      meta.reqUI.valid = meta.reqUI.valid || { python: false, pkgs: {} };
    }
    return meta;
  }
  // backfill for old projects
  const fixed = {
    python: "3.11.7",
    requirements: [],
    reqPanelOpen: true,
    ...(meta || {}),
  };
  lsSet(keyMeta(id), fixed);
  return fixed;
}

export function setProjectMeta(id, meta) {
  const current = getProjectMeta(id);
  const next = { ...current, ...(meta || {}) };
  lsSet(keyMeta(id), next);
  const all = listProjects().map(p => p.id === id ? { ...p, updatedAt: new Date().toISOString() } : p);
  setProjects(all);
  return next;
}
