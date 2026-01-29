// pyVersions.js
// Hard-coded Python patch list: 3.9.0 → 3.13.7 (finals only; incl. recalled 3.9.3)

export const KNOWN_PY_PATCHES = [
  // 3.9.x
  "3.9.0","3.9.1","3.9.2","3.9.3","3.9.4","3.9.5","3.9.6","3.9.7","3.9.8","3.9.9",
  "3.9.10","3.9.11","3.9.12","3.9.13","3.9.14","3.9.15","3.9.16","3.9.17","3.9.18",
  "3.9.19","3.9.20","3.9.21","3.9.22","3.9.23",

  // 3.10.x
  "3.10.0","3.10.1","3.10.2","3.10.3","3.10.4","3.10.5","3.10.6","3.10.7","3.10.8",
  "3.10.9","3.10.10","3.10.11","3.10.12","3.10.13","3.10.14","3.10.15","3.10.16",
  "3.10.17","3.10.18",

  // 3.11.x
  "3.11.0","3.11.1","3.11.2","3.11.3","3.11.4","3.11.5","3.11.6","3.11.7","3.11.8",
  "3.11.9","3.11.10","3.11.11","3.11.12","3.11.13",

  // 3.12.x
  "3.12.0","3.12.1","3.12.2","3.12.3","3.12.4","3.12.5","3.12.6","3.12.7","3.12.8",
  "3.12.9","3.12.10","3.12.11",

  // 3.13.x
  "3.13.0","3.13.1","3.13.2","3.13.3","3.13.4","3.13.5","3.13.6","3.13.7",
];

export const KNOWN_PY_PATCH_SET = new Set(KNOWN_PY_PATCHES);

export function isKnownPythonPatch(v) {
  const s = String(v || "").trim();
  return KNOWN_PY_PATCH_SET.has(s);
}

export function latestPatchFor(majorMinor) {
  const mm = String(majorMinor || "").trim();
  if (!/^\d+\.\d+$/.test(mm)) return null;
  // Filtre toutes les x.y.*
  const list = KNOWN_PY_PATCHES.filter(v => v.startsWith(mm + "."));
  if (!list.length) return null;
  // Les tableaux ci-dessus sont ordonnés en croissant → dernier = patch max
  return list[list.length - 1];
}
