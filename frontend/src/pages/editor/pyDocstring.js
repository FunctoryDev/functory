// src/pages/editor/pyDocstring.js

// Docstring de def main(...) (triple quotes) + fallback commentaires au-dessus
export function extractMainDocstringFromCode(code = "") {
  const lines = String(code || "").split(/\r?\n/);

  // 1) localiser def main(...)
  let i = lines.findIndex((l) => /^\s*def\s+main\s*\(/.test(l));
  if (i === -1) return "";

  // concat sig jusqu'au ':'
  let sig = lines[i].trim(), j = i;
  while (!/:\s*$/.test(sig) && j + 1 < lines.length) { j++; sig += " " + lines[j].trim(); }

  // 2) première ligne non vide du corps
  let k = j + 1;
  while (k < lines.length && /^\s*$/.test(lines[k])) k++;
  if (k >= lines.length) return "";

  const first = lines[k];
  const indent = (first.match(/^(\s*)/) || ["",""])[1];
  let s = first.trimStart();

  // accepte préfixes r/u/f/fr/rf + """ ou '''
  const m = s.match(/^([rRuUfF]{0,2})("""|''')/);
  if (!m) {
    // Fallback: commentaires (# …) immédiatement au-dessus de def main
    const comm = [];
    let p = i - 1, sawAny = false;
    while (p >= 0 && (/^\s*$/.test(lines[p]) || /^\s*#/.test(lines[p]))) {
      if (/^\s*#/.test(lines[p])) { comm.push(lines[p].replace(/^\s*#\s?/, "")); sawAny = true; }
      else if (sawAny) break; // coupe au premier blanc après un bloc de #
      p--;
    }
    comm.reverse();
    return comm.join("\n").trim();
  }

  const quote = m[2];                    // """ ou '''
  s = s.slice(m[0].length);              // après l’ouverture

  // docstring sur une ligne
  const once = s.indexOf(quote);
  if (once !== -1) return s.slice(0, once).trim();

  // multi-lignes jusqu’à la fermeture
  const out = [];
  for (let t = k + 1; t < lines.length; t++) {
    let L = lines[t];
    const closeAt = L.indexOf(quote);
    if (closeAt !== -1) { out.push(L.slice(0, closeAt)); break; }
    if (indent && L.startsWith(indent)) L = L.slice(indent.length);
    out.push(L);
  }

  // nettoyer indentation / blancs
  while (out.length && /^\s*$/.test(out[0])) out.shift();
  while (out.length && /^\s*$/.test(out[out.length - 1])) out.pop();
  if (!out.length) return "";

  const indents = out.filter(x => /\S/.test(x)).map(x => (x.match(/^(\s*)/)||["",""])[1].length);
  const minIndent = indents.length ? Math.min(...indents) : 0;
  return out.map(x => x.slice(minIndent)).join("\n").trim();
}
