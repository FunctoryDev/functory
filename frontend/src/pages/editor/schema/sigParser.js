// src/pages/editor/schema/sigParser.js
// Helpers: extraction signature def main(...), parsing args, mapping vers JSON Schema

// 1) Extrait "def main(...)" (première occurrence)
export function extractMainSignatureFromCode(code = "") {
  if (!code) return null;
  // Tolère espaces/retours lignes. Capture jusqu'à ")"
  const re = /def\s+main\s*\(([\s\S]*?)\)\s*:/m;
  const m = re.exec(code);
  if (!m) return null;
  return `def main(${m[1]})`;
}

// 2) Normalise l'espacement de la signature
export function normalizeSignature(sig) {
  if (!sig) return null;
  return sig
    .replace(/\s+/g, " ")
    .replace(/\s*\(\s*/g, "(")
    .replace(/\s*\)\s*/g, ")")
    .replace(/\s*:\s*$/g, ":")
    .trim();
}

// 3) Découpe les paramètres de manière sûre (ignore virgules dans (),[],{}, et dans strings)
function safeSplitArgs(argsStr) {
  const out = [];
  let cur = "";
  let depthParen = 0, depthBrack = 0, depthBrace = 0;
  let quote = null; // '"' ou "'"
  for (let i = 0; i < argsStr.length; i++) {
    const ch = argsStr[i];
    const prev = i > 0 ? argsStr[i - 1] : null;

    // Gestion strings
    if (!quote && (ch === '"' || ch === "'")) {
      quote = ch;
      cur += ch;
      continue;
    } else if (quote) {
      cur += ch;
      if (ch === quote && prev !== "\\") quote = null;
      continue;
    }

    // Profondeur
    if (ch === "(") depthParen++;
    else if (ch === ")") depthParen = Math.max(0, depthParen - 1);
    else if (ch === "[") depthBrack++;
    else if (ch === "]") depthBrack = Math.max(0, depthBrack - 1);
    else if (ch === "{") depthBrace++;
    else if (ch === "}") depthBrace = Math.max(0, depthBrace - 1);

    if (ch === "," && depthParen === 0 && depthBrack === 0 && depthBrace === 0) {
      if (cur.trim()) out.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  if (cur.trim()) out.push(cur.trim());
  return out.filter(Boolean);
}

// 4) Parse "name: type = default" en { name, hint, default }
function parseOneArg(token) {
  // enlève / *args, **kwargs
  if (/^\*{1,2}/.test(token)) return null;

  // name [: type] [= default]
  let name = token;
  let hint = null;
  let defv = undefined;

  // Sépare default
  const eqIdx = token.indexOf("=");
  if (eqIdx >= 0) {
    const left = token.slice(0, eqIdx).trim();
    const right = token.slice(eqIdx + 1).trim();
    name = left;
    defv = parseDefaultLiteral(right);
  }

  // Sépare type hint
  const colonIdx = name.indexOf(":");
  if (colonIdx >= 0) {
    hint = name.slice(colonIdx + 1).trim();
    name = name.slice(0, colonIdx).trim();
  } else {
    name = name.trim();
  }

  if (!name) return null;
  return { name, hint, default: defv };
}

function parseDefaultLiteral(s) {
  if (!s) return undefined;
  const low = s.trim();

  // None
  if (/^None$/i.test(low)) return null;
  // Booléens
  if (/^True$/i.test(low)) return true;
  if (/^False$/i.test(low)) return false;
  // Nombres
  if (/^[+-]?\d+$/.test(low)) return parseInt(low, 10);
  if (/^[+-]?\d*\.\d+(e[+-]?\d+)?$/i.test(low) || /^[+-]?\d+\.?$/.test(low)) return parseFloat(low);
  // Chaînes
  if ((low.startsWith('"') && low.endsWith('"')) || (low.startsWith("'") && low.endsWith("'"))) {
    try { return JSON.parse(low.replace(/'/g, '"')); } catch { return low.slice(1, -1); }
  }
  // Structures simples
  if (low.startsWith("[") || low.startsWith("{")) {
    try { return JSON.parse(low.replace(/'/g, '"')); } catch { return undefined; }
  }
  return undefined;
}

// 5) Convertit l’indication de type Python → type JSON Schema
function mapHintToJsonType(hint, defv) {
  if (!hint) {
    // devine depuis défaut
    if (typeof defv === "boolean") return "boolean";
    if (typeof defv === "number") return Number.isInteger(defv) ? "integer" : "number";
    if (defv == null) return "string";
    return "string";
  }
  const h = hint.trim().toLowerCase();
  if (/\bfilepath\b/.test(h) || /\bpath\b/.test(h) || /\bpathlib\.path\b/.test(h)) return "string";
  if (/\bint\b/.test(h)) return "integer";
  if (/\bfloat\b|\bdecimal\b/.test(h)) return "number";
  if (/\bbool\b/.test(h)) return "boolean";
  if (/\bstr\b/.test(h)) return "string";
  if (/\blist\b|\btyping\.list\b|\bsequence\b/.test(h)) return "array";
  if (/\bdict\b|\btyping\.dict\b|\bmapping\b/.test(h)) return "object";
  return "string";
}

function detectXui(hint, name) {
  const h = (hint || "").trim().toLowerCase();
  if (/\bfilepath\b/.test(h) || /\bpath\b/.test(h) || /\bpathlib\.path\b/.test(h)) return "filepath";
  // fallback heuristique: nom de param se terminant par *_path
  const n = (name || "").toLowerCase();
  if (n.endsWith("_path") || n === "path" || n.endsWith("filepath") || n.endsWith("file_path")) return "filepath";
  return null;
}

// === Extraction et parsing de fields() ===

/**
 * Extrait le corps de la fonction fields() du code Python.
 * Retourne le dictionnaire Python parsé ou null.
 *
 * Exemple d'utilisation dans main.py:
 *
 * def fields():
 *     return {
 *         "categorie": {
 *             "type": "select",
 *             "options": ["Fruits", "Légumes", "Viandes"]
 *         },
 *         "produit": {
 *             "type": "select",
 *             "dependsOn": "categorie",
 *             "options": {
 *                 "Fruits": ["Pomme", "Banane", "Orange"],
 *                 "Légumes": ["Carotte", "Tomate", "Oignon"],
 *                 "Viandes": ["Boeuf", "Poulet", "Porc"]
 *             }
 *         }
 *     }
 */
export function extractFieldsFromCode(code = "") {
  if (!code) return null;

  const lines = String(code).split(/\r?\n/);
  let startIdx = lines.findIndex((l) => /^\s*def\s+fields\s*\(\s*\)\s*:/.test(l));
  if (startIdx === -1) return null;

  // Trouver l'indentation de base de la fonction
  const baseIndent = (lines[startIdx].match(/^(\s*)/) || ["", ""])[1].length;

  // Chercher le return { ... }
  let returnStart = -1;
  for (let i = startIdx + 1; i < lines.length; i++) {
    const line = lines[i];
    // Si on sort de la fonction (nouvelle def ou dedent au niveau base)
    if (/^\s*def\s+/.test(line) && (line.match(/^(\s*)/) || ["", ""])[1].length <= baseIndent) {
      break;
    }
    if (/^\s*return\s*\{/.test(line)) {
      returnStart = i;
      break;
    }
  }

  if (returnStart === -1) return null;

  // Extraire tout le dictionnaire retourné (gère les multi-lignes avec comptage des accolades)
  let dictStr = "";
  let braceCount = 0;
  let started = false;

  for (let i = returnStart; i < lines.length; i++) {
    const line = lines[i];

    // Compter les accolades (en ignorant celles dans les strings)
    for (let j = 0; j < line.length; j++) {
      const ch = line[j];
      if (ch === "{") {
        braceCount++;
        started = true;
      } else if (ch === "}") {
        braceCount--;
      }
    }

    // Ajouter la ligne au dictionnaire
    if (i === returnStart) {
      // Enlever "return" du début
      dictStr += line.replace(/^\s*return\s*/, "") + "\n";
    } else {
      dictStr += line + "\n";
    }

    // Si on a fermé toutes les accolades, on arrête
    if (started && braceCount === 0) {
      break;
    }
  }

  // Parser le dictionnaire Python en objet JavaScript
  return parsePythonDict(dictStr.trim());
}

/**
 * Parse un dictionnaire Python simple en objet JavaScript.
 * Gère: strings, numbers, bools, None, lists, dicts imbriqués
 */
function parsePythonDict(dictStr) {
  if (!dictStr) return null;

  try {
    // Convertir la syntaxe Python vers JSON
    let jsonStr = dictStr
      // True/False/None
      .replace(/\bTrue\b/g, "true")
      .replace(/\bFalse\b/g, "false")
      .replace(/\bNone\b/g, "null")
      // Single quotes vers double quotes (simple, ne gère pas les cas complexes)
      .replace(/'/g, '"')
      // Trailing commas (retirer les virgules avant } ou ])
      .replace(/,(\s*[}\]])/g, "$1");

    return JSON.parse(jsonStr);
  } catch (e) {
    console.warn("[fields] Failed to parse fields() dict:", e);
    return null;
  }
}

/**
 * Fusionne la configuration des fields() dans le schema généré depuis la signature.
 * @param {Object} schema - Le schema généré par inputsSchemaFromArgs
 * @param {Object} fieldsConfig - La config extraite de fields()
 * @returns {Object} - Le schema enrichi
 */
export function mergeFieldsConfig(schema, fieldsConfig) {
  if (!fieldsConfig || !schema?.properties) return schema;

  const result = { ...schema, properties: { ...schema.properties } };

  for (const [fieldName, config] of Object.entries(fieldsConfig)) {
    if (!result.properties[fieldName]) continue;

    const prop = { ...result.properties[fieldName] };

    // Type select avec options statiques
    if (config.type === "select" && Array.isArray(config.options)) {
      prop.enum = config.options;
      if (config.default !== undefined) prop.default = config.default;
    }

    // Type select avec options dynamiques (dépendantes d'un autre champ)
    if (config.type === "select" && config.dependsOn) {
      prop["x-dependsOn"] = config.dependsOn;
      prop["x-dynamicOptions"] = config.options; // { "parent_value": ["option1", "option2"], ... }
      // On met les options du premier parent comme enum initial
      if (typeof config.options === "object" && !Array.isArray(config.options)) {
        const firstKey = Object.keys(config.options)[0];
        if (firstKey) {
          prop.enum = config.options[firstKey];
        }
      }
    }

    // Description / label
    if (config.description) prop.description = config.description;
    if (config.title) prop.title = config.title;
    if (config.label) prop.title = config.label;

    // Placeholder
    if (config.placeholder) prop["x-placeholder"] = config.placeholder;

    // Min/max pour les nombres
    if (config.min !== undefined) prop.minimum = config.min;
    if (config.max !== undefined) prop.maximum = config.max;

    // Default value override
    if (config.default !== undefined && prop.default === undefined) {
      prop.default = config.default;
    }

    result.properties[fieldName] = prop;
  }

  return result;
}

// === API exportée ===

// Retourne un tableau d'args [{ name, type, default, required }]
export function parsePythonSignature(signature /* "def main(x:int=1, y='a')" */) {
  if (!signature) return [];
  const m = /def\s+main\s*\(([\s\S]*?)\)\s*:?$/i.exec(signature);
  if (!m) return [];
  const argsArea = m[1].trim();
  if (!argsArea) return [];

  const tokens = safeSplitArgs(argsArea);
  const out = [];
  for (const tk of tokens) {
    const parsed = parseOneArg(tk);
    if (!parsed) continue;
    const type = mapHintToJsonType(parsed.hint, parsed.default);
    const required = parsed.default === undefined;
    const xui = detectXui(parsed.hint, parsed.name);
    out.push({ name: parsed.name, type, default: parsed.default, required, xui });
  }
  return out;
}

// Construit un JSON Schema { type:"object", properties, required }
export function inputsSchemaFromArgs(args = []) {
  const properties = {};
  const required = [];
  for (const a of args) {
    const spec = { type: a.type, title: a.name };
    if (a.xui) spec["x-ui"] = a.xui;
    properties[a.name] = spec;
    if (a.default !== undefined) properties[a.name].default = a.default;
    if (a.required) required.push(a.name);
  }
  const schema = { type: "object", properties };
  if (required.length) schema.required = required;
  return schema;
}
