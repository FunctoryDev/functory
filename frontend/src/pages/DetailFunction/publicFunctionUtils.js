import { inputsSchemaFromArgs, parsePythonSignature } from "@/App";

export const NAME_RE = /^[A-Za-z0-9._-]+$/;
export const HIDDEN_NAMESPACE = "user";

export function to6(x) {
  const n = Number(x ?? 0);
  if (!isFinite(n) || n < 0) return 0;
  return Math.round(n * 1e6) / 1e6;
}

export function pick(obj, path, fallback = undefined) {
  try {
    const parts = path.split(".");
    let v = obj;
    for (const p of parts) v = v?.[p];
    return v === undefined ? fallback : v;
  } catch {
    return fallback;
  }
}

export function coalesce(...vals) {
  for (const v of vals) if (v !== undefined && v !== null) return v;
  return undefined;
}

export function isOwnerOfFunction(me, fn) {
  const meId = me?.user_id ?? me?.userId ?? me?.id;
  const createdBy =
    fn?.created_by ?? fn?.creator?.user_id ?? fn?.creator?.id ?? fn?.createdBy;
  return meId && createdBy && String(meId) === String(createdBy);
}

export function canEditFunction(me, fn) {
  const admin = !!(me?.is_admin || me?.is_moderator || me?.is_mod);
  return admin || isOwnerOfFunction(me, fn);
}

export function normalizeMonetization(info) {
  const m =
    info?.monetization ??
    pick(info, "latest_version.manifest.pricing") ??
    {};
  const pf = coalesce(m.price_fixed_tokens, m.fixed_fee, m.price_fixed, 0);
  const pps = coalesce(
    m.price_per_second_tokens,
    m.margin_per_sec,
    m.price_per_second,
    0
  );
  return {
    price_fixed_tokens: to6(pf),
    price_per_second_tokens: to6(pps),
    creator_share_pct: coalesce(m.creator_share_pct, 70),
    platform_share_pct: coalesce(m.platform_share_pct, 30),
    // Dynamic pricing fields
    pricing_mode: m.pricing_mode || m.mode || "fixed",
    pricing_summary: m.pricing_summary || null,
    pricing_description: m.pricing_description || null,
    pricing_code: m.pricing_code || null,
  };
}

// 🔴 renforce les contraintes pour que "requis" signifie "non-vide"
function enforceRequiredNonEmpty(schema) {
  if (!schema || typeof schema !== "object") return schema;
  const s = { ...schema, properties: { ...(schema.properties || {}) } };
  const req = Array.isArray(s.required) ? s.required : [];
  for (const k of req) {
    const def = s.properties?.[k];
    if (!def || typeof def !== "object") continue;

    // string (incl. FilePath) → minLength: 1
    if (
      def.type === "string" ||
      def.format === "filepath" ||
      (Array.isArray(def.type) && def.type.includes("string"))
    ) {
      s.properties[k] = { minLength: 1, ...def };
    }

    // array requis → au moins un élément
    if (def.type === "array" && def.minItems == null) {
      s.properties[k] = { minItems: 1, ...def };
    }

    // object requis → au moins une propriété (optionnel)
    if (def.type === "object" && def.minProperties == null) {
      s.properties[k] = { minProperties: 1, ...def };
    }
  }
  return s;
}

// ---- UI overlay: merge input_ui { k: { title, hint, placeholder, examples? } } dans le JSON Schema
export function mergeInputUi(schema, ui) {
  if (!schema || typeof schema !== "object") return schema;
  const s = { ...schema, properties: { ...(schema.properties || {}) } };
  if (!ui || typeof ui !== "object") return s;
  for (const [k, u] of Object.entries(ui)) {
    const def = s.properties?.[k];
    if (!def || typeof def !== "object") continue;
    const next = { ...def };
    if (u.title) next.title = String(u.title);
    // JSON Schema -> 'description' pour le hint
    if (u.hint) next.description = String(u.hint);
    if (u.placeholder) next.placeholder = String(u.placeholder); // utilisé par certains renderers
    if (Array.isArray(u.examples) && u.examples.length) next.examples = u.examples;
    s.properties[k] = next;
  }
  return s;
}

export function getInputUi(info) {
  // Supporte toutes les variantes que le backend peut renvoyer
  const paths = [
    "latest_version.manifest.ui.input_ui",     // ✅ nouvelle (celle de tes logs)
    "latest_version.manifest.meta.input_ui",   // ancien chemin
    "latest_version.manifest.input_ui",        // fallback
    "manifest.ui.input_ui",                    // au cas où
    "manifest.meta.input_ui",
    "input_ui",
  ];
  for (const p of paths) {
    const v = pick(info, p);
    if (v && typeof v === "object" && Object.keys(v).length) return v;
  }
  return {};
}

/**
 * Construit le schéma d'inputs à partir des infos backend.
 * - Priorité à latest_version.manifest.args si présent
 * - Sinon parse manifest.signature ("def main(...) -> ...")
 * - Puis renforce les "required" pour qu'un champ vide déclenche une erreur visible
 */

export function buildSchemaFromInfo(info) {
  const manifest = pick(info, "latest_version.manifest") || info?.manifest || {};
  const overlayUi = getInputUi(info);

  // Récupérer la configuration des fields si elle existe
  const fieldsConfig = manifest.fields_config || pick(info, "latest_version.manifest.fields_config");

  console.log("[DEBUG buildSchemaFromInfo] manifest:", manifest);
  console.log("[DEBUG buildSchemaFromInfo] fieldsConfig:", fieldsConfig);

  // 1) Base schema
  let base = null;
  const args = Array.isArray(manifest.args) ? manifest.args : [];
  console.log("[DEBUG buildSchemaFromInfo] args:", args);
  if (args.length) {
    base = inputsSchemaFromArgs(args);
    console.log("[DEBUG buildSchemaFromInfo] base from args:", base);
  } else {
    const sig = manifest.signature || info?.signature || "";
    console.log("[DEBUG buildSchemaFromInfo] signature:", sig);
    if (typeof sig === "string" && sig.trim()) {
      try {
        const parsedArgs = parsePythonSignature(sig);
        console.log("[DEBUG buildSchemaFromInfo] parsedArgs:", parsedArgs);
        base = inputsSchemaFromArgs(parsedArgs);
        console.log("[DEBUG buildSchemaFromInfo] base from signature:", base);
      } catch {}
    }
  }
  const strengthened = enforceRequiredNonEmpty(
    base || { type: "object", properties: {} }
  );
  console.log("[DEBUG buildSchemaFromInfo] strengthened:", strengthened);

  // 2) Fusionner la configuration des fields si elle existe
  let withFields = strengthened;
  if (fieldsConfig && typeof fieldsConfig === "object") {
    withFields = mergeFieldsConfig(strengthened, fieldsConfig);
    console.log("[DEBUG buildSchemaFromInfo] after mergeFieldsConfig:", withFields);
  }

  // 3) Appliquer l'UI overlay
  const result = mergeInputUi(withFields, overlayUi);
  console.log("[DEBUG buildSchemaFromInfo] final result:", result);
  return result;
}

// Fonction pour fusionner la configuration des fields dans le schema
function mergeFieldsConfig(schema, fieldsConfig) {
  if (!fieldsConfig) return schema;

  const result = {
    ...schema,
    properties: { ...(schema?.properties || {}) }
  };

  for (const [fieldName, config] of Object.entries(fieldsConfig)) {
    // Si le champ n'existe pas dans le schéma, on vérifie s'il est dans la signature
    // Sinon on le crée comme un champ string par défaut
    if (!result.properties[fieldName]) {
      // Le champ est défini dans fields() mais pas dans la signature
      // On le crée avec un type par défaut basé sur la config
      if (config.type === "number") {
        result.properties[fieldName] = { type: "number" };
      } else if (config.type === "boolean") {
        result.properties[fieldName] = { type: "boolean" };
      } else if (config.type === "select" && Array.isArray(config.options)) {
        // Pour un select avec options, créer directement avec l'enum
        result.properties[fieldName] = {
          type: "string",
          enum: config.options
        };
      } else {
        // Par défaut, string
        result.properties[fieldName] = { type: "string" };
      }
    }

    const prop = { ...result.properties[fieldName] };

    // Type select avec options statiques
    if (config.type === "select") {
      // Si des options sont fournies dans fields(), les utiliser
      if (Array.isArray(config.options)) {
        prop.enum = config.options;
      }
      // Sinon, conserver l'enum existant du schema (venant de la signature)
      // L'enum existant est déjà dans prop car on fait prop = { ...result.properties[fieldName] }

      // Appliquer la valeur par défaut si spécifiée
      if (config.default !== undefined) {
        prop.default = config.default;
      }
    }

    // Type select avec options dynamiques (dépendantes d'un autre champ)
    if (config.type === "select" && config.dependsOn) {
      prop["x-dependsOn"] = config.dependsOn;
      prop["x-dynamicOptions"] = config.options; // { "parent_value": ["option1", "option2"], ... }

      // Pour l'enum initial, on doit regarder quelle est la valeur par défaut du parent
      if (typeof config.options === "object" && !Array.isArray(config.options)) {
        // Chercher la valeur par défaut du parent
        const parentField = result.properties[config.dependsOn];
        let parentDefaultValue = null;

        if (parentField) {
          // Si le parent a une valeur par défaut explicite
          if (parentField.default !== undefined) {
            parentDefaultValue = parentField.default;
          }
          // Sinon, prendre la première option du parent
          else if (parentField.enum && Array.isArray(parentField.enum) && parentField.enum.length > 0) {
            parentDefaultValue = parentField.enum[0];
          }
        }

        // Si on n'a pas trouvé de valeur parent, prendre la première clé disponible
        if (!parentDefaultValue) {
          parentDefaultValue = Object.keys(config.options)[0];
        }

        // Définir l'enum basé sur la valeur parent
        if (parentDefaultValue && config.options[parentDefaultValue]) {
          prop.enum = config.options[parentDefaultValue];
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

export function defaultsFromSchema(schema) {
  const props = schema?.properties || {};
  const initial = {};

  for (const k of Object.keys(props)) {
    const def = props[k];

    if (def && Object.prototype.hasOwnProperty.call(def, "default")) {
      initial[k] = def.default;
    } else if (def?.enum && Array.isArray(def.enum) && def.enum.length > 0) {
      // Pour les enums (selects), utiliser la première option comme valeur par défaut
      initial[k] = def.enum[0];
    } else if (def?.type === "boolean") {
      initial[k] = false;
    } else if (def?.type === "number" || def?.type === "integer") {
      initial[k] = 0;
    } else if (def?.type === "object") {
      initial[k] = {};
    } else if (def?.type === "array") {
      initial[k] = [];
    } else {
      initial[k] = ""; // string par défaut → vide (erreur visible au submit si requis)
    }
  }

  // Gérer les champs dépendants : initialiser avec les bonnes options
  for (const k of Object.keys(props)) {
    const def = props[k];
    if (def?.["x-dependsOn"] && def?.["x-dynamicOptions"]) {
      const parentKey = def["x-dependsOn"];
      const parentValue = initial[parentKey];

      // Si on n'a pas encore de valeur et qu'on a des options dynamiques
      if (!initial[k] || initial[k] === "") {
        if (parentValue && def["x-dynamicOptions"][parentValue]) {
          const options = def["x-dynamicOptions"][parentValue];
          if (Array.isArray(options) && options.length > 0) {
            initial[k] = options[0];
          }
        }
        // Si le parent n'a pas de valeur, mais qu'on a un enum (qui a été défini dans mergeFieldsConfig)
        else if (!initial[k] && def.enum && Array.isArray(def.enum) && def.enum.length > 0) {
          initial[k] = def.enum[0];
        }
      }
    }
  }

  return initial;
}

export function getDescription(info) {
  const candidates = [
    info?.description,
    pick(info, "function.description"),
    pick(info, "latest_version.manifest.description"),
    pick(info, "latest_version.manifest.meta.description"),
  ]
    .map((v) => (typeof v === "string" ? v.trim() : ""))
    .filter(Boolean);
  return candidates[0] || "";
}


