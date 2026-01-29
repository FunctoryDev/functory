// src/pages/AdminPage.jsx
import React, { useMemo, useState } from "react";
import { Page, useAuth, cls } from "@/App";

import {
  AdminOverviewSection
} from "./admin/sections/AdminOverviewSection";
import {
  AdminLeaderboardsSection
} from "./admin/sections/AdminLeaderboardsSection";
import { AdminRunsSection } from "./admin/sections/AdminRunsSection";
import {
  AdminCatalogQualitySection
} from "./admin/sections/AdminCatalogQualitySection";
import { AdminStorageSection } from "./admin/sections/AdminStorageSection";
import { AdminSecuritySection } from "./admin/sections/AdminSecuritySection";
import { AdminWaitlistSection } from "./admin/sections/AdminWaitlistSection";
import { AdminSignupsSection } from "./admin/sections/AdminSignupsSection";
import { AdminActivationSection } from "./admin/sections/AdminActivationSection";
import { AdminArticlesSection } from "./admin/sections/AdminArticlesSection";
import { AdminBlogsZombiesSection } from "./admin/sections/AdminBlogsZombiesSection";
import { AdminFunctoryScoutingSection } from "./admin/sections/AdminFunctoryScoutingSection";
import { AdminRunsStatsSection } from "./admin/sections/AdminRunsStatsSection";
import { AdminRateLimitsSection } from "./admin/sections/AdminRateLimitsSection";
import { AdminGhostAccountsSection } from "./admin/sections/AdminGhostAccountsSection";

import { Card } from "./admin/AdminUI";

/* Petit helper de config : ajouter un dashboard = ajouter une entrée ici */
const ADMIN_SECTIONS = [
  {
    id: "overview",
    label: "Overview",
    description: "Users, keys, tokens & functions health.",
    component: AdminOverviewSection,
  },
  {
    id: "runs-stats",
    label: "Runs & Marge",
    description: "Volume runs et marge Functory (24h, 7j, 30j).",
    component: AdminRunsStatsSection,
  },
  {
    id: "signups",
    label: "Signups",
    description: "Recent registrations & signup windows.",
    component: AdminSignupsSection,
  },
  {
    id: "activation",
    label: "Activation",
    description: "Signup → API keys, runs & functions.",
    component: AdminActivationSection,
  },
  {
    id: "leaderboards",
    label: "Leaderboards",
    description: "Top spenders, earners & functions.",
    component: AdminLeaderboardsSection,
  },
  {
    id: "runs",
    label: "Runs",
    description: "Recent executions & billing details.",
    component: AdminRunsSection,
  },
  {
    id: "catalog",
    label: "Catalog quality",
    description: "Missing metadata & private activity.",
    component: AdminCatalogQualitySection,
  },
  {
    id: "articles",
    label: "Articles",
    description: "Import generated articles into core.",
    component: AdminArticlesSection,
  },
  {
    id: "blogs-zombies",
    label: "Blogs Zombies",
    description: "WordPress blogs for SEO & content marketing.",
    component: AdminBlogsZombiesSection,
  },
  {
    id: "functory-scouting",
    label: "Functory Scouting",
    description: "Identify developers with compute-intensive code.",
    component: AdminFunctoryScoutingSection,
  },
  {
    id: "storage",
    label: "Storage",
    description: "Buckets, largest files & stale uploads.",
    component: AdminStorageSection,
  },
  {
    id: "rate-limits",
    label: "Rate Limits",
    description: "Quotas API keys, limites AI et alertes.",
    component: AdminRateLimitsSection,
  },
  {
    id: "security",
    label: "Security",
    description: "IP allowances, demo tokens, revoked JWTs.",
    component: AdminSecuritySection,
  },
  {
    id: "ghost-accounts",
    label: "Ghost Accounts",
    description: "Comptes fantomes et automatisations.",
    component: AdminGhostAccountsSection,
  },
  {
    id: "waitlist",
    label: "Waitlist",
    description: "Totals, confirmations & referrer performance.",
    component: AdminWaitlistSection,
  },
];

export default function AdminPage() {
  const { me } = useAuth();
  const [active, setActive] = useState("overview");

  // 403 guard
  if (!me?.is_admin) {
    return (
      <Page title="Admin" hideHeader>
        <div className="space-y-8">
          <header className="space-y-3">
            <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">
              Admin
            </h1>
            <p className="max-w-2xl text-sm md:text-base text-neutral-600">
              Read-only dashboard.
            </p>
          </header>
          <Card>
            <div className="text-neutral-800">
              <b>403.</b> This area is restricted to administrators.
            </div>
          </Card>
        </div>
      </Page>
    );
  }

  const activeSection = useMemo(
    () => ADMIN_SECTIONS.find((s) => s.id === active) || ADMIN_SECTIONS[0],
    [active]
  );
  const ActiveComponent = activeSection.component;

  return (
    <Page title="Admin" hideHeader>
      <div className="text-black space-y-8 md:space-y-10">
        {/* Hero global */}
        <header className="space-y-3">
          <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">
            Admin — overview & health
          </h1>
          <p className="max-w-2xl text-sm md:text-base text-neutral-600">
            A clear, read-only view of users, usage, monetization, storage and
            safety signals. Pick a dashboard on the left.
          </p>
        </header>

        {/* Layout : menu gauche + contenu */}
        <div className="grid gap-6 lg:grid-cols-[220px,minmax(0,1fr)]">
          {/* Menu latéral */}
          <nav className="space-y-3">
            <Card hover={false} className="p-3 md:p-4">
              <div className="text-xs font-medium uppercase tracking-wide text-neutral-500 mb-2">
                Admin dashboards
              </div>
              <div className="flex flex-col gap-1">
                {ADMIN_SECTIONS.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setActive(s.id)}
                    className={cls(
                      "w-full text-left px-3 py-2 rounded-lg text-sm",
                      "transition-colors",
                      active === s.id
                        ? "bg-slate-900 text-white"
                        : "bg-neutral-50 hover:bg-neutral-100 text-neutral-800"
                    )}
                  >
                    <div className="font-medium">{s.label}</div>
                    <div className="text-[11px] text-neutral-500 line-clamp-2">
                      {s.description}
                    </div>
                  </button>
                ))}
              </div>
            </Card>
          </nav>

          {/* Contenu de la section active */}
          <div className="space-y-6">
            <ActiveComponent />
            <p className="text-xs md:text-sm text-neutral-600">
              Export CSV buttons are available on most sections for quick
              sharing.
            </p>
          </div>
        </div>
      </div>
    </Page>
  );
}
