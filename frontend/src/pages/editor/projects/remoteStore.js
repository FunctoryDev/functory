// src/pages/editor/projects/remoteStore.js
import { apiFetch } from "../../../App";

export async function listProjects({ jwt }) {
  return await apiFetch("/editor/projects", { jwt });
}

export async function createProject({ name, kind = "multi" }, { jwt }) {
  return await apiFetch("/editor/projects", {
    method: "POST", json: { name, kind }, jwt,
  });
}

export async function deleteProject(id, { jwt }) {
  return await apiFetch(`/editor/projects/${id}`, { method: "DELETE", jwt });
}

export async function renameProject(id, newName, { jwt }) {
  return await apiFetch(`/editor/projects/${id}`, {
    method: "PATCH", json: { name: newName }, jwt,
  });
}

export async function loadProjectState(id, { jwt }) {
  return await apiFetch(`/editor/projects/${id}/state`, { jwt });
}

export async function saveProjectState(id, state, { jwt }) {
  return await apiFetch(`/editor/projects/${id}/state`, {
    method: "PUT", json: state, jwt,
  });
}

// ===== FS helpers =====
export async function writeFile(id, path, content, { jwt }) {
  return await apiFetch(`/editor/projects/${id}/fs/file`, {
    method: "PUT",
    json: { path, content },
    jwt,
  });
}

export async function mkdir(id, path, { jwt }) {
  return await apiFetch(`/editor/projects/${id}/fs/folder`, {
    method: "POST",
    json: { path },
    jwt,
  });
}

export async function movePath(id, from, to, kind = "file", { jwt }) {
  return await apiFetch(`/editor/projects/${id}/fs/move`, {
    method: "POST",
    json: { from, to, kind },
    jwt,
  });
}

export async function deletePath(id, path, kind = "file", { jwt }) {
  const q = new URLSearchParams({ path, kind }).toString();
  return await apiFetch(`/editor/projects/${id}/fs?${q}`, {
    method: "DELETE",
    jwt,
  });
}

export async function fetchSnapshot(id, { jwt, maxBytes = 5_000_000 } = {}) {
  const qs = new URLSearchParams({ include_content: "1", max_bytes: String(maxBytes) });
  return await apiFetch(`/editor/projects/${id}/fs/snapshot?${qs.toString()}`, { jwt });
}

// ===== GitHub Import helpers =====
export async function analyzeGitHubRepo(repoUrl, { jwt }) {
  return await apiFetch("/github/analyze", {
    method: "POST",
    json: { repo_url: repoUrl },
    jwt,
  });
}

export async function generateFunctionFromGitHub(payload, { jwt }) {
  return await apiFetch("/github/generate", {
    method: "POST",
    json: payload,
    jwt,
  });
}