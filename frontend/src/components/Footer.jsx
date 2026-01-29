// src/components/Footer.jsx
import React, { memo } from "react";
import { Link } from "react-router-dom";
import { useApi } from "@/app-ctx";
import { cls } from "@/App";
import Logo from "@/assets/logo.png";

// Icons
import {
  Github,
  Twitter,
  Disc,
} from "lucide-react";

/* -------------------- Visual Atoms (Allégés) -------------------- */

// Background simplifié : on garde la grille + un léger dégradé,
// mais on supprime les gros blobs floutés + mix-blend qui coûtent cher.
const FooterBackground = memo(() => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-[var(--surface)] pointer-events-none">
    {/* Grille légère */}
    <div className="absolute inset-0 opacity-30 bg-[linear-gradient(to_right,var(--border)_1px,transparent_1px),linear-gradient(to_bottom,var(--border)_1px,transparent_1px)] bg-[size:40px_40px]" />

    {/* Liseré "northern lights" ultra light sans blur ni mix-blend */}
    <div className="absolute bottom-0 left-0 w-full h-40 bg-gradient-to-t from-[var(--bg)] via-transparent to-transparent" />
  </div>
));

// Lien de footer avec soulignement animé, sans underline bleu natif
const FooterLink = memo(({ to, href, children }) => {
  const isExternal = !!href;
  const Component = isExternal ? "a" : Link;
  const props = isExternal
    ? {
        href,
        target: href.startsWith("http") ? "_blank" : undefined,
        rel: "noreferrer",
      }
    : { to };

  return (
    <Component
      {...props}
      className="group flex items-center text-[15px] text-[var(--text-muted)] hover:text-[var(--text)] transition-colors duration-300 py-1.5 w-fit no-underline decoration-transparent"
    >
      <span className="relative">
        {children}
        {/* Underline animé */}
        <span className="absolute left-0 -bottom-0.5 w-0 h-px bg-[var(--text)] transition-all duration-300 group-hover:w-full" />
      </span>
    </Component>
  );
});

const SocialLink = memo(({ href, icon: Icon, label }) => (
  <a
    href={href}
    target="_blank"
    rel="noreferrer"
    aria-label={label}
    className="group relative flex items-center justify-center h-10 w-10 rounded-full bg-[var(--bg-elev1)] border border-[var(--border)] text-[var(--text-muted)] transition-all duration-300 hover:bg-[var(--text)] hover:border-[var(--text)] hover:text-[var(--surface)] hover:-translate-y-1 hover:shadow-lg"
  >
    <Icon size={18} strokeWidth={1.5} />
  </a>
));

/* -------------------- Status Indicator -------------------- */
// Version sans animation permanente (pas de animate-ping).
const MinimalStatus = () => {
  const { data: health } = useApi("/health");
  const statusOk = String(health?.status || "").toLowerCase() === "ok";

  return (
    <div
      className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[var(--surface)] border border-[var(--border)] shadow-sm cursor-default"
    >
      <span className="relative flex h-2 w-2">
        <span
          className={cls(
            "relative inline-flex rounded-full h-2 w-2",
            statusOk ? "bg-[var(--success)]" : "bg-[var(--warning)]"
          )}
        />
      </span>
      <span className="text-xs font-semibold text-[var(--text-muted)] transition-colors">
        {statusOk ? "Systems Operational" : "Maintenance"}
      </span>
    </div>
  );
};

/* -------------------- Main Footer -------------------- */

const Footer = () => {
  const YEAR = new Date().getFullYear();

  const columns = [
    {
      title: "Product",
      links: [
        { label: "Functions", to: "/catalog" },
        { label: "Editor", to: "/editor" },
        { label: "Pricing", to: "/pricing" },
        { label: "Changelog", to: "/changelog" },
      ],
    },
    {
      title: "Developers",
      links: [
        { label: "Documentation", to: "/docs/how-to-function" },
        { label: "SDKs & API", to: "/docs/sdks" },
        { label: "API Reference", href: "/api-doc" },
        { label: "MCP Server", to: "/docs/mcp" },
      ],
    },
    {
      title: "Resources",
      links: [
        { label: "Community", href: "https://discord.gg/functory" },
        { label: "Help Center", href: "/contact" },
        { label: "Blog", to: "/articles" },
      ],
    },
    {
      title: "Company",
      links: [
        { label: "About", to: "/about" },
        { label: "Roadmap", to: "/roadmap" },
        { label: "Terms", to: "/legal/terms" },
        { label: "Privacy", to: "/legal/privacy" },
      ],
    },
  ];

  return (
    <footer className="relative border-t border-[var(--border)] bg-[var(--surface)] pt-24 pb-12 overflow-hidden">
      <FooterBackground />

      <div className="max-w-7xl mx-auto px-6 relative z-10">
        <div className="flex flex-col lg:flex-row justify-between gap-16 lg:gap-8 mb-24">
          {/* Brand Identity */}
          <div className="lg:w-1/3 flex flex-col items-start">
            <Link to="/" className="flex items-center gap-2 mb-6 group">
              <div className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--text)] text-[var(--surface)] shadow-xl transition-transform duration-300 group-hover:rotate-6">
                <img
                  src={Logo}
                  alt="Functory logo"
                  className="h-6 w-6 object-contain"
                />
              </div>
              <span className="text-2xl font-bold tracking-tighter text-[var(--text)]">
                Functory.
              </span>
            </Link>

            <p className="text-lg text-[var(--text-muted)] font-light leading-relaxed max-w-sm mb-8">
              The universal compute layer. <br />
              <span className="text-[var(--text)] font-medium">Build</span>,{" "}
              <span className="text-[var(--text)] font-medium">Ship</span>, and{" "}
              <span className="text-[var(--text)] font-medium">Earn</span> on your
              terms.
            </p>

            <MinimalStatus />
          </div>

          {/* Navigation Grid */}
          <div className="lg:w-2/3 grid grid-cols-2 md:grid-cols-4 gap-10 lg:pl-20">
            {columns.map((col, idx) => (
              <div key={idx} className="flex flex-col gap-6">
                <h3 className="font-semibold text-[var(--text)] tracking-tight flex items-center gap-2">
                  {col.title}
                </h3>
                <ul className="flex flex-col gap-3">
                  {col.links.map((link, i) => (
                    <li key={i}>
                      <FooterLink to={link.to} href={link.href}>
                        {link.label}
                      </FooterLink>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        {/* Footer Bottom */}
        <div className="pt-8 border-t border-[var(--border)] flex flex-col-reverse md:flex-row items-center justify-between gap-6">
          <div className="flex flex-col sm:flex-row items-center gap-6 text-sm text-[var(--text-muted)] font-medium">
            <span>© {YEAR} Functory Inc.</span>
            <span className="hidden sm:inline-block w-1 h-1 rounded-full bg-[var(--border)]" />
            <div className="flex gap-6">
              <Link
                to="/legal/privacy"
                className="hover:text-[var(--text)] transition-colors"
              >
                Privacy
              </Link>
              <Link
                to="/legal/terms"
                className="hover:text-[var(--text)] transition-colors"
              >
                Terms
              </Link>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <SocialLink
              href="https://x.com/functory"
              icon={Twitter}
              label="Twitter"
            />
            <SocialLink
              href="https://github.com/functory-dev/functory"
              icon={Github}
              label="GitHub"
            />
            <SocialLink
              href="https://discord.gg/functory"
              icon={Disc}
              label="Discord"
            />
          </div>
        </div>
      </div>
    </footer>
  );
};

export default memo(Footer);
