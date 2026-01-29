// src/pages/IdeasPage/api.js
import { apiFetch } from "@/App";

// === Ideas feed & actions ===
export async function listIdeas({ sort = "top", limit = 20, offset = 0, jwt } = {}) {
  const qs = new URLSearchParams({ sort, limit, offset }).toString();
  return apiFetch(`/v0/ideas?${qs}`, { jwt });
}

export async function upvoteIdea(id, { jwt }) {
  return apiFetch(`/v0/ideas/${id}/upvote`, { method: "POST", jwt });
}
export async function unvoteIdea(id, { jwt }) {
  return apiFetch(`/v0/ideas/${id}/upvote`, { method: "DELETE", jwt });
}
export async function deleteIdea(id, { jwt }) {
  return apiFetch(`/v0/ideas/${id}`, { method: "DELETE", jwt });
}

// === Comments ===
export async function listComments(ideaId, { jwt } = {}) {
  return apiFetch(`/v0/ideas/${ideaId}/comments`, { jwt });
}
export async function addComment(ideaId, body, { jwt }) {
  return apiFetch(`/v0/ideas/${ideaId}/comments`, { method: "POST", json: { body }, jwt });
}
export async function deleteComment(commentId, { jwt }) {
  return apiFetch(`/v0/ideas/comments/${commentId}`, { method: "DELETE", jwt });
}

// === Candidates / Suggestions ===
export async function listCandidates(ideaId, { jwt }) {
  // Passer le tenant_id si connu (permet l’accès même sans JWT)
  return async function(ideaIdInner, { jwt: jwtInner, tenant_id } = {}) {
    const qs = tenant_id ? `?tenant_id=${encodeURIComponent(tenant_id)}` : "";
    return apiFetch(`/v0/ideas/${ideaIdInner}/candidates${qs}`, { method: "GET", jwt: jwtInner });
  }(ideaId, { jwt, tenant_id: arguments[1]?.tenant_id });
}
export async function proposeCandidate(ideaId, { function_id, note, jwt }) {
  return apiFetch(`/v0/ideas/${ideaId}/candidates`, { method: "POST", json: { function_id, note }, jwt });
}
export async function acceptCandidate(ideaId, candidateId, { jwt }) {
  return apiFetch(`/v0/ideas/${ideaId}/candidates/${candidateId}/accept`, { method: "POST", jwt });
}
export async function rejectCandidate(ideaId, candidateId, { reason, jwt }) {
  return apiFetch(`/v0/ideas/${ideaId}/candidates/${candidateId}/reject`, { method: "POST", json: { reason }, jwt });
}

// === Functions listing for a user (profile) ===
export async function listUserFunctionsByHandle(handle, { offset = 0, limit = 6, jwt } = {}) {
  const qs = new URLSearchParams({ offset, limit }).toString();
  return apiFetch(`/profiles/handle/${encodeURIComponent(handle)}/functions?${qs}`, { method: "GET", jwt });
}

// === Function meta (best effort; adapt to your API) ===
export async function getFunctionMeta(functionId, { jwt } = {}) {
  const tries = [
    `/v0/functions/${encodeURIComponent(functionId)}`,
    `/functions/${encodeURIComponent(functionId)}`,
  ];
  for (const path of tries) {
    try {
      const out = await apiFetch(path, { method: "GET", jwt });
      if (out && typeof out === "object") return out;
    } catch {}
  }
  // Fallback minimal
  return { id: functionId, name: functionId, description: "", keywords: [] };
}
