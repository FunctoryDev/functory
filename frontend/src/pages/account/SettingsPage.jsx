// src/pages/account/SettingsPage.jsx
import React, { useEffect, useMemo, useState, useCallback } from "react";
import { Page, Button, useApi, useAuth, apiFetch, cls, useToast } from "@/App";
import { useSettings } from "@/settings";
import { motion } from "framer-motion";
import { Save, AlertCircle, Check, Sliders, Loader2 } from "lucide-react";

/* ---------------- Helpers ---------------- */

function deepEqual(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

function toOrderedEntries(schema) {
  const props = schema?.properties || {};
  const entries = Object.entries(props).map(([k, d]) => {
    const sec = d["x-section"] || "General";
    const ord = typeof d["x-order"] === "number" ? d["x-order"] : 999;
    return [k, d, sec, ord];
  });

  const bySection = {};
  const sectionMinOrder = {};
  for (const [k, d, sec, ord] of entries) {
    bySection[sec] ||= [];
    bySection[sec].push([k, d, ord]);
    sectionMinOrder[sec] = Math.min(sectionMinOrder[sec] ?? ord, ord);
  }

  for (const sec of Object.keys(bySection)) {
    bySection[sec].sort((a, b) => (a[2] - b[2]) || String(a[0]).localeCompare(String(b[0])));
  }

  const sections = Object.keys(bySection).sort((a, b) => {
    const oa = sectionMinOrder[a] ?? 999;
    const ob = sectionMinOrder[b] ?? 999;
    if (oa !== ob) return oa - ob;
    return a.localeCompare(b);
  });

  return { sections, bySection };
}

function computeDefaults(schema) {
  const props = schema?.properties || {};
  const out = {};
  for (const [k, d] of Object.entries(props)) {
    if ("default" in d) out[k] = d.default;
    else {
      const t = String(d.type || "string").toLowerCase();
      out[k] = t === "boolean" ? false : t === "number" ? 0 : "";
    }
  }
  return out;
}

function applyVisibleIf(defn, form) {
  const cond = defn?.["x-visible-if"];
  if (!cond) return true;
  const f = cond.field;
  if (!f) return true;
  const expected = cond.equals;
  return form[f] === expected;
}

/* ---------------- Visual Atoms ---------------- */

const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-page pointer-events-none">
    <div className="absolute h-full w-full bg-[linear-gradient(to_right,var(--border)_1px,transparent_1px),linear-gradient(to_bottom,var(--border)_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)] opacity-30"></div>
  </div>
);

/* ---------------- Loading Skeleton ---------------- */

function SettingsSkeleton() {
  return (
    <div className="space-y-8 animate-pulse">
      {/* Fake Header */}
      <div className="flex justify-between items-end mb-16">
        <div className="space-y-4">
           <div className="h-4 w-32 bg-elevated rounded"></div>
           <div className="h-16 w-64 md:w-96 bg-elevated rounded-lg"></div>
           <div className="h-4 w-48 bg-elevated rounded"></div>
        </div>
        <div className="h-14 w-32 bg-elevated rounded-full"></div>
      </div>

      {/* Fake Sections */}
      {[1, 2].map((i) => (
        <div key={i} className="rounded-[2rem] border border-default bg-surface p-10 h-64">
           <div className="h-8 w-40 bg-elevated rounded mb-8"></div>
           <div className="space-y-6">
              <div className="h-10 w-full bg-page rounded-xl"></div>
              <div className="h-10 w-full bg-page rounded-xl"></div>
              <div className="h-10 w-full bg-page rounded-xl"></div>
           </div>
        </div>
      ))}
    </div>
  );
}

/* ---------------- Field widgets ---------------- */

function ToggleSwitch({ checked, onChange, ariaLabel }) {
  const toggle = useCallback(() => onChange(!checked), [checked, onChange]);

  const onKeyDown = (e) => {
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      toggle();
    }
  };

  return (
    <button
      type="button"
      role="switch"
      aria-checked={!!checked}
      aria-label={ariaLabel || "Toggle"}
      onClick={toggle}
      onKeyDown={onKeyDown}
      className={cls(
        "relative inline-flex h-8 w-14 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2",
        checked ? "bg-[var(--text)]" : "bg-[var(--border)]"
      )}
    >
      <span
        aria-hidden="true"
        className={cls(
          "pointer-events-none inline-block h-7 w-7 transform rounded-full bg-[var(--surface)] shadow ring-0 transition duration-200 ease-in-out",
          checked ? "translate-x-6" : "translate-x-0"
        )}
      />
    </button>
  );
}

function BooleanField({ value, onChange, label }) {
  return (
    <div className="flex items-center justify-end w-full">
      <ToggleSwitch checked={!!value} onChange={onChange} ariaLabel={label || "Enabled"} />
    </div>
  );
}

function NumberField({ value, onChange, min, max, unit, placeholder }) {
  return (
    <div className="flex items-center gap-2 justify-end w-full relative group">
      <input
        type="number"
        className="block w-32 rounded-xl border-0 bg-[var(--bg-elev1)] py-2.5 px-4 text-[var(--text)] shadow-sm ring-1 ring-inset ring-transparent placeholder:text-[var(--text-muted)] focus:bg-[var(--surface)] focus:ring-2 focus:ring-inset focus:ring-[var(--ring)] sm:text-sm sm:leading-6 transition-all font-mono text-right"
        value={value ?? ""}
        onChange={(e) => {
          const v = e.target.value;
          onChange(v === "" ? "" : Number(v));
        }}
        min={min}
        max={max}
        placeholder={placeholder || "0"}
      />
      {unit && <span className="text-sm font-medium text-[var(--text-muted)]">{unit}</span>}
    </div>
  );
}

function SelectField({ value, onChange, options, disabledValues }) {
  const disabledSet = new Set(disabledValues || []);
  return (
    <div className="w-full flex justify-end">
      <div className="relative">
        <select
          className="appearance-none cursor-pointer block w-full min-w-[140px] rounded-xl border-0 bg-[var(--bg-elev1)] py-2.5 pl-4 pr-10 text-[var(--text)] shadow-sm ring-1 ring-inset ring-transparent focus:bg-[var(--surface)] focus:ring-2 focus:ring-[var(--ring)] sm:text-sm sm:leading-6 transition-all font-medium"
          value={value ?? ""}
          onChange={(e) => onChange(e.target.value)}
        >
          {options.map((o) => (
            <option
              key={String(o.value)}
              value={o.value}
              disabled={disabledSet.has(o.value)}
            >
              {o.label ?? o.value}
              {disabledSet.has(o.value) ? " (Soon)" : ""}
            </option>
          ))}
        </select>
        <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-[var(--text-muted)]">
           <svg className="h-4 w-4 fill-current" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z"/></svg>
        </div>
      </div>
    </div>
  );
}

function StringField({ value, onChange, placeholder }) {
  return (
    <div className="w-full flex justify-end">
      <input
        type="text"
        className="block w-full max-w-sm rounded-xl border-0 bg-[var(--bg-elev1)] py-2.5 px-4 text-[var(--text)] shadow-sm ring-1 ring-inset ring-transparent placeholder:text-[var(--text-muted)] focus:bg-[var(--surface)] focus:ring-2 focus:ring-inset focus:ring-[var(--ring)] sm:text-sm sm:leading-6 transition-all"
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder || ""}
      />
    </div>
  );
}

/* ---------------- Row Component ---------------- */

function FieldRow({ k, defn, value, onChange, dirty }) {
  const t = String(defn?.type || "string").toLowerCase();
  const help = defn?.["x-help"];
  const placeholder = defn?.["x-placeholder"];
  const unit = defn?.["x-unit"];
  const hasEnum = Array.isArray(defn?.enum);
  const enumLabels = defn?.["x-enum-labels"];
  const disabledOptions = defn?.["x-enum-disabled"] || [];
  const min = defn?.minimum, max = defn?.maximum;

  let control = null;
  if (t === "boolean") {
    control = <BooleanField value={!!value} onChange={onChange} label={defn?.title || k} />;
  } else if (t === "number") {
    control = (
      <NumberField
        value={value}
        onChange={onChange}
        min={min}
        max={max}
        unit={unit}
        placeholder={placeholder}
      />
    );
  } else if (hasEnum) {
    const opts = defn.enum.map((v, i) => ({
      value: v,
      label: enumLabels?.[i] ?? v,
    }));
    control = (
      <SelectField
        value={value ?? defn.default ?? ""}
        onChange={onChange}
        options={opts}
        disabledValues={disabledOptions}
      />
    );
  } else {
    control = (
      <StringField
        value={value ?? ""}
        onChange={onChange}
        placeholder={placeholder}
      />
    );
  }

  return (
    <div className={cls(
      "group py-5 first:pt-0 last:pb-0 transition-colors duration-300 rounded-xl px-2 -mx-2",
      dirty ? "bg-[var(--warning)]/10" : "hover:bg-[var(--bg-elev1)]"
    )}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex-1 min-w-0 pr-4">
          <label className="text-base font-semibold text-[var(--text)] flex items-center gap-2">
            {defn?.title || k}
            {dirty && (
              <span className="flex h-2 w-2 relative">
                 <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[var(--warning)] opacity-75"></span>
                 <span className="relative inline-flex rounded-full h-2 w-2 bg-[var(--warning)]"></span>
              </span>
            )}
          </label>
          {help && (
            <p className="mt-1 text-sm text-[var(--text-muted)] leading-relaxed max-w-lg">
              {help}
            </p>
          )}
        </div>
        <div className="shrink-0 sm:w-auto w-full">
          {control}
        </div>
      </div>
    </div>
  );
}

/* ---------------- Page ---------------- */

const FADE_VARIANTS = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: "easeOut" } }
};

const STAGGER_CONTAINER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.1 } }
};

export default function SettingsPage() {
  const { jwt } = useAuth();
  const toast = useToast(); 
  const { refresh: refreshSettings } = useSettings();

  // Fetch data
  const { data: schemaRes } = useApi("/me/settings/schema");
  const { data: settingsRes, refetch } = useApi("/me/settings");

  // Loading state detection
  const isLoading = !schemaRes || !settingsRes;

  const schema = schemaRes?.schema || { type: "object", properties: {} };
  const defaults = useMemo(() => computeDefaults(schema), [schemaRes]);
  const initial = settingsRes?.settings || defaults;

  const [form, setForm] = useState(initial);

  useEffect(() => {
    if (settingsRes?.settings) {
        setForm(settingsRes.settings);
    }
  }, [settingsRes]);

  const { sections, bySection } = useMemo(
    () => toOrderedEntries(schema),
    [schema]
  );

  const diff = useMemo(() => {
    const d = {};
    const keys = Object.keys(schema?.properties || {});
    for (const k of keys) {
      if (!deepEqual(form?.[k], initial?.[k])) d[k] = form?.[k];
    }
    return d;
  }, [form, initial, schema]);

  const hasDirty = Object.keys(diff).length > 0;

  const setField = useCallback((k, v) => {
    setForm((f) => ({ ...f, [k]: v }));
  }, []);

  const visible = useCallback((def) => applyVisibleIf(def, form), [form]);

  const onSave = async () => {
    if (!hasDirty) return;
    try {
      await apiFetch("/me/settings", { method: "PATCH", json: diff, jwt });
      await refetch?.();
      await refreshSettings?.();
      window.dispatchEvent(new Event("functory:settings:refresh"));
      
      if (toast && toast.push) {
        toast.push("Settings saved successfully", "success");
      }
    } catch (e) {
      if (toast && toast.push) {
        toast.push("Failed to save settings", "error");
      }
      throw e;
    }
  };

  return (
    <Page hideHeader>
      <div className="relative min-h-screen w-full text-[var(--text)] pb-20">

        {/* Background Atmosphere */}
        <GridPattern />
        <div className="absolute top-[-10%] left-[-10%] w-[500px] h-[500px] bg-[var(--primary)]/10 rounded-full blur-[100px] pointer-events-none" />
        
        <div className="max-w-4xl mx-auto px-6 pt-12 md:pt-24 relative z-10">
          
          {/* Si LOADING: Affiche le Skeleton */}
          {isLoading ? (
            <SettingsSkeleton />
          ) : (
            <>
              {/* HEADER */}
              <motion.div
                initial={{ opacity: 0, y: 30 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                className="flex flex-col md:flex-row md:items-end justify-between gap-8 mb-16 md:mb-24"
              >
                <div>
                  <div className="flex items-center gap-3 mb-4">
                    <div className="p-2 bg-[var(--text)] text-[var(--surface)] rounded-lg">
                        <Sliders size={20} />
                    </div>
                    <h2 className="text-sm font-bold tracking-widest text-[var(--text-muted)] uppercase">Configuration</h2>
                  </div>
                  <h1 className="text-5xl md:text-7xl font-bold tracking-tighter text-[var(--text)]">
                    Settings<span className="text-[var(--text-muted)]">.</span>
                  </h1>
                  <p className="mt-4 text-xl text-[var(--text-muted)] font-light max-w-lg">
                    Manage your preferences and engine configurations.
                  </p>
                </div>

                <div className="sticky top-6 z-50 md:static">
                  <Button
                    className={cls(
                      "relative overflow-hidden h-14 rounded-full px-8 text-lg font-bold shadow-xl transition-all duration-300 transform",
                      hasDirty
                        ? "bg-[var(--text)] text-[var(--surface)] hover:scale-105 hover:shadow-2xl ring-4 ring-[var(--text)]/10"
                        : "bg-[var(--surface)] text-[var(--text-muted)] border border-[var(--border)] cursor-not-allowed"
                    )}
                    disabled={!hasDirty}
                    onClick={onSave}
                    type="button"
                  >
                    <div className="flex items-center gap-3">
                      {hasDirty ? <Save size={20} /> : <Check size={20} />}
                      <span>{hasDirty ? "Save Changes" : "Up to date"}</span>
                    </div>
                  </Button>
                </div>
              </motion.div>

              {/* LISTE DES SECTIONS */}
              <motion.div 
                variants={STAGGER_CONTAINER}
                initial="hidden"
                animate="visible"
                className="space-y-8"
              >
                {sections.length === 0 ? (
                    <div className="p-10 text-center text-[var(--text-muted)] bg-[var(--bg-elev1)] rounded-3xl border border-[var(--border)]">
                        No settings available.
                    </div>
                ) : (
                    sections.map((sec) => (
                    <motion.section
                        key={sec}
                        variants={FADE_VARIANTS}
                        className="group relative overflow-hidden rounded-[2rem] border border-[var(--border)] bg-[var(--surface)] p-8 md:p-10 shadow-sm transition-all duration-500 hover:shadow-xl hover:border-[var(--text-muted)]/30"
                    >
                        {/* Firefox optimization: pas de backdrop-blur, juste opacité */}
                        <div className="absolute top-0 right-0 w-64 h-64 bg-[var(--bg-elev1)] rounded-bl-[100px] opacity-0 group-hover:opacity-100 transition-opacity duration-700 pointer-events-none -z-10" />

                        <h2 className="text-xl md:text-2xl font-bold tracking-tight text-[var(--text)] mb-8 pb-4 border-b border-[var(--border)] flex items-center gap-3">
                        {sec}
                        </h2>

                        <div className="divide-y divide-[var(--border)]/50">
                        {(bySection[sec] || []).map(([k, defn, _ord]) => {
                            if (!visible(defn)) return null;
                            const isDirty = !deepEqual(form?.[k], initial?.[k]);
                            return (
                            <FieldRow
                                key={k}
                                k={k}
                                defn={defn}
                                value={form?.[k]}
                                onChange={(v) => setField(k, v)}
                                dirty={isDirty}
                            />
                            );
                        })}
                        </div>
                    </motion.section>
                    ))
                )}
              </motion.div>

              <div className="mt-24 text-center">
                <p className="text-[var(--text-muted)] text-sm flex items-center justify-center gap-2">
                  <AlertCircle size={14} /> Changes are applied immediately to new function runs upon save.
                </p>
              </div>
            </>
          )}

        </div>
      </div>
    </Page>
  );
}