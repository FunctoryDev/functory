// src/components/Header.jsx
import React, { useState, useRef, useEffect } from "react";
import { Link, NavLink, useNavigate, useLocation } from "react-router-dom";
import { createPortal } from "react-dom";
import { AnimatePresence, motion } from "framer-motion";

// Icons
import {
  Search as IconSearch,
  Edit3 as IconEditor,
  Users as IconCommunity,
  Code2 as IconDevelopers,
  BookOpen as IconResources,
  Lightbulb as IconIdea,
  FileCode2 as IconHowTo,
  BookText as IconDocs,
  BadgeDollarSign as IconPricing,
  History as IconChangelog, // Alias pour le lien Changelog
  Info as IconAbout,
  Menu as IconMenu,
  X as IconClose,
  LogIn as IconLogIn,
  BookOpen as IconBookOpen,
  Route as IconRoadmap,
  Layers as IconMyFunctions,
  Heart as IconFavorites,
  FolderOpen as IconMyFiles,
  Sparkles as IconSaas,
  ChevronDown,
  LogOut,
  User,
  Settings,
  CreditCard,
  Key,
  Activity,
  History, // Importé directement ici pour "My Runs", plus besoin de la fonction en bas
  Shield,
  Plug as IconMCP, // Icon for MCP
  Package as IconSDK // Icon for SDKs
} from "lucide-react";

import { useAuth, useApi, cls, fmtInt, IfAdmin } from "@/app-ctx";
import { usePriceDisplay, useSettings } from "@/settings";
import { backendURL } from "@/lib/config";
import { trackEvent } from "@/lib/analytics";

import Logo from "../assets/logo.png";
import TopUpModal from "@/components/TopUpModal";

// --- Utilitaires & Hooks ---

function useOnClickOutside(ref, onOutside) {
  useEffect(() => {
    function handler(e) {
      if (!ref.current) return;
      if (!ref.current.contains(e.target)) onOutside?.(e);
    }
    document.addEventListener("mousedown", handler);
    document.addEventListener("touchstart", handler, { passive: true });
    return () => {
      document.removeEventListener("mousedown", handler);
      document.removeEventListener("touchstart", handler);
    };
  }, [ref, onOutside]);
}

// --- Composants UI Atomiques ---

const MobileNavItem = ({ to, href, children, icon: Icon, onClick, className }) => {
  const content = (
    <>
      {Icon && (
        <Icon className="h-4 w-4 text-slate-900 group-hover:text-blue-600 transition-colors" />
      )}
      <span className="flex-1">{children}</span>
    </>
  );

  const baseClass = cls(
    "group flex items-center gap-3 px-3 py-2.5 text-base font-medium rounded-xl transition-all duration-200",
    "text-slate-600 hover:text-blue-600 hover:bg-slate-50",
    className
  );

  if (to) {
    return (
      <NavLink
        to={to}
        onClick={onClick}
        className={({ isActive }) =>
          cls(baseClass, isActive ? "bg-blue-50 text-blue-700 font-semibold" : "")
        }
      >
        {content}
      </NavLink>
    );
  }

  return (
    <a
      href={href}
      target={href?.startsWith("http") ? "_blank" : undefined}
      rel="noreferrer"
      onClick={onClick}
      className={baseClass}
    >
      {content}
    </a>
  );
};

const DesktopNavPill = ({ to, icon: Icon, children, isHomePage }) => {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        cls(
          "inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium transition-all duration-200",
          isHomePage
            ? isActive
              ? "bg-white/20 text-white"
              : "text-white/70 hover:text-white hover:bg-white/10"
            : isActive
              ? "bg-slate-100 text-blue-700"
              : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
        )
      }
    >
      {Icon && <Icon className={cls("h-4 w-4", isHomePage ? "text-white" : "text-slate-900")} />}
      {children}
    </NavLink>
  );
};

const DropdownItem = ({ to, href, icon: Icon, children, onClick, isHomePage = false }) => {
  const content = (
    <>
      {Icon && <Icon className={cls("h-4 w-4 opacity-80 group-hover:opacity-100", isHomePage ? "text-white" : "text-slate-900")} />}
      <span>{children}</span>
    </>
  );
  const baseClass = cls(
    "group flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors",
    isHomePage
      ? "text-neutral-300 hover:text-white hover:bg-white/10"
      : "text-slate-600 hover:text-blue-600 hover:bg-slate-50"
  );

  if (to) {
    return <NavLink to={to} onClick={onClick} className={baseClass}>{content}</NavLink>;
  }
  return <a href={href} target="_blank" rel="noreferrer" onClick={onClick} className={baseClass}>{content}</a>;
};

const Dropdown = ({ label, icon: Icon, children, align = "left", mobile = false, isHomePage = false }) => {
  const [open, setOpen] = useState(false);
  const boxRef = useRef(null);
  const closeTimer = useRef(null);

  useOnClickOutside(boxRef, () => setOpen(false));

  const cancelClose = () => {
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
  };
  const openNow = () => {
    cancelClose();
    setOpen(true);
  };
  const closeSoon = (ms = 150) => {
    cancelClose();
    closeTimer.current = setTimeout(() => setOpen(false), ms);
  };

  if (mobile) {
    return (
      <div className="py-1">
        <button
          onClick={() => setOpen(!open)}
          className={cls(
            "flex w-full items-center justify-between px-3 py-3 text-base font-medium transition-colors rounded-xl",
            open ? "text-slate-900 bg-slate-50" : "text-slate-700 hover:bg-slate-50"
          )}
        >
          <span className="flex items-center gap-3">
            {Icon && <Icon className="h-4 w-4 text-slate-900" />}
            {label}
          </span>
          <ChevronDown className={cls("h-4 w-4 transition-transform text-slate-400", open && "rotate-180")} />
        </button>
        <AnimatePresence>
          {open && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="flex flex-col gap-1 pl-4 pb-2 pt-1">
                <div className="border-l-2 border-slate-100 pl-2 flex flex-col gap-1">
                  {children}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }

  return (
    <div
      ref={boxRef}
      className="relative h-full flex items-center"
      onMouseEnter={openNow}
      onMouseLeave={() => closeSoon(200)}
    >
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className={cls(
          "inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium transition-all duration-200",
          isHomePage
            ? open
              ? "bg-white/20 text-white"
              : "text-white/70 hover:text-white hover:bg-white/10"
            : open
              ? "bg-slate-100 text-slate-900"
              : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
        )}
        aria-expanded={open}
      >
        {Icon && <Icon className={cls("h-4 w-4", isHomePage ? "text-white" : "text-slate-900")} />}
        {label}
        <ChevronDown className={cls("h-3.5 w-3.5 transition-transform duration-200 opacity-50", isHomePage && "text-white", open && "rotate-180")} />
      </button>

      <div className={cls("absolute left-0 w-full h-4 top-full", open ? "block" : "hidden")} />

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.98 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            className={cls(
              "absolute top-[calc(100%+0.5rem)] z-50 min-w-[240px] p-2 rounded-xl shadow-xl",
              isHomePage
                ? "bg-neutral-900 border border-white/10 shadow-black/50 ring-1 ring-white/5"
                : "bg-white border border-slate-100 shadow-slate-200/50 ring-1 ring-black/5",
              align === "right" ? "right-0" : "left-0 origin-top-left"
            )}
          >
            {children}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

// --- Composant de Contenu de Navigation ---

const NavigationContent = ({ mobile, onNav, isHomePage = false }) => {
   const { me } = useAuth();
   const { settings } = useSettings() || {};
   // Le mode développeur est désormais contrôlé uniquement par le réglage utilisateur,
   // même pour les admins.
   const isDev = !!settings?.["ui.is_developer"];
   const isBetaTester = !!settings?.["ui.is_beta_tester"];

   // For desktop, we need to pass isHomePage to DropdownItem
   const Item = mobile
     ? MobileNavItem
     : (props) => <DropdownItem {...props} isHomePage={isHomePage} />;

  return (
    <>
      {mobile ? (
        <>
          <MobileNavItem to="/catalog" onClick={onNav} icon={IconSearch}>Search</MobileNavItem>
          {me && isDev && (
           <MobileNavItem to="/editor" onClick={onNav} icon={IconEditor}>
             Editor
           </MobileNavItem>
         )}
        </>
      ) : (
        <>
          <DesktopNavPill to="/catalog" icon={IconSearch} isHomePage={isHomePage}>Search</DesktopNavPill>
          {me && isDev && (
           <DesktopNavPill to="/editor" icon={IconEditor} isHomePage={isHomePage}>
             Editor
           </DesktopNavPill>
         )}
        </>
      )}

      <Dropdown label="Community" icon={IconCommunity} mobile={mobile} isHomePage={isHomePage}>
        <Item to="/ideas" onClick={onNav} icon={IconIdea}>Ideas Leaderboard</Item>
        <div className={cls("px-3 py-2 text-xs italic", isHomePage && !mobile ? "text-neutral-500" : "text-slate-400")}>More coming soon...</div>
      </Dropdown>

      {isDev && (
        <Dropdown label="Developers" icon={IconDevelopers} mobile={mobile} isHomePage={isHomePage}>
          <Item to="/docs/how-to-function" onClick={onNav} icon={IconHowTo}>
            How to build a function
          </Item>
          <Item to="/docs/sdks" onClick={onNav} icon={IconSDK}>
            SDKs & API
          </Item>
          <Item
            to="/api-doc"
            onClick={onNav}
            icon={IconDocs}
          >
            API Reference
          </Item>
          <Item
            to="/docs/mcp"
            onClick={onNav}
            icon={IconMCP}
          >
            MCP Reference
          </Item>
        </Dropdown>
      )}

      {isDev && (
        <Dropdown label="Resources" icon={IconResources} mobile={mobile} isHomePage={isHomePage}>
          <Item to="/roadmap" onClick={onNav} icon={IconRoadmap}>
            Roadmap
          </Item>
          <Item to="/changelog" onClick={onNav} icon={IconChangelog}>
            Changelog
          </Item>
          <Item to="/b/ideas" onClick={onNav} icon={IconBookOpen}>
            Articles
          </Item>
          <Item to="/pricing" onClick={onNav} icon={IconPricing}>
            Pricing
          </Item>
          <Item to="/about" onClick={onNav} icon={IconAbout}>
            About
          </Item>
        </Dropdown>
      )}
    </>
  );
};

// --- Main Header ---

export default function Header() {
  const { jwt, setJwt, setApiKey, me } = useAuth();
  const { data: tokenInfo, refetch: refetchTokens } = useApi(me ? "/me/tokens/balance" : null);
  const { display, tokensText } = usePriceDisplay();
  const { settings } = useSettings() || {};
  const isDev = !!settings?.["ui.is_developer"];
  const isBetaTester = !!settings?.["ui.is_beta_tester"];
  const { data: profile } = useApi(jwt ? "/me/profile" : null);
  const nav = useNavigate();
  const location = useLocation();
  const isHomePage = location.pathname === "/";
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [topUpOpen, setTopUpOpen] = useState(false);
  
  // État local pour le toggle mobile (tokens affichés ou non)
  const [mobileShowTokens, setMobileShowTokens] = useState(display === "tokens");

  const balanceVal = (tokenInfo?.balance ?? 0) / 1000;
  const [mounted, setMounted] = useState(false);

  useEffect(() => { setMounted(true); }, []);

  // Track if scrolled past hero (approximately viewport height)
  const [pastHero, setPastHero] = useState(false);

  // Dark header mode: only on home page AND while hero is visible
  const isHomeHero = isHomePage && !pastHero;

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 10);
      // On home page, detect when scrolled past the hero section
      if (isHomePage) {
        setPastHero(window.scrollY > window.innerHeight * 0.7);
      }
    };
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, [isHomePage]);

  useEffect(() => {
    if (!mounted) return;
    document.body.style.overflow = mobileOpen ? "hidden" : "";
    return () => { document.body.style.overflow = ""; };
  }, [mobileOpen, mounted]);

  useEffect(() => {
    const onRefresh = () => refetchTokens?.();
    window.addEventListener("functory:tokens:refresh", onRefresh);
    return () => window.removeEventListener("functory:tokens:refresh", onRefresh);
  }, [refetchTokens]);

  const startOidc = (forceLogin = false, hintEmail = null) => {
    trackEvent("login_attempt", { method: "oidc" });
    const redir = `${window.location.origin}/auth/callback`;
    let url = backendURL(`/auth/oidc/start?redirect=${encodeURIComponent(redir)}`);
    if (forceLogin) url += "&prompt=login&max_age=0";
    if (hintEmail) url += `&login_hint=${encodeURIComponent(hintEmail)}`;
    window.location.assign(url);
  };

  const signOut = async () => {
    trackEvent("logout");
    try { await fetch(backendURL("/auth/logout"), { method: "POST", credentials: "include" }); } catch { }
    try {
      localStorage.removeItem("jwt"); localStorage.removeItem("apiKey");
      localStorage.removeItem("wl_email"); localStorage.removeItem("wl_token"); localStorage.removeItem("wl_ref_code");
      localStorage.setItem("wl:auto_snooze_until", String(Date.now() + 10 * 60 * 1000));
    } catch { }
    setJwt(""); setApiKey("");
    sessionStorage.setItem("auth:justLoggedOut", "1");
    setTimeout(() => sessionStorage.removeItem("auth:justLoggedOut"), 10000);
    nav("/waitlist", { replace: true });
    setMobileOpen(false);
  };

  const displayHandle = profile?.username ? `@${profile.username}` : (me?.email ? me.email.split("@")[0] : "Account");
  const onNav = () => setMobileOpen(false);

  return (
    <>
      <header
        className={cls(
          "sticky top-0 z-50 w-full transition-all duration-300",
          isHomeHero
            ? scrolled
              ? "bg-white/80 md:bg-black/80 backdrop-blur-md border-b border-slate-200/80 md:border-white/10 shadow-sm"
              : "bg-white md:bg-black border-b border-transparent"
            : scrolled
              ? "bg-white/80 backdrop-blur-md border-b border-slate-200/80 shadow-sm"
              : "bg-white border-b border-transparent"
        )}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          {/* Logo + Navigation Gauche */}
          <div className="flex items-center gap-6 md:gap-8">
            <Link
              to="/"
              onClick={onNav}
              className="group flex items-center gap-2.5 focus:outline-none"
            >
              <div className={cls(
                "relative flex h-9 w-9 items-center justify-center rounded-lg shadow-lg transition-transform duration-300 group-hover:scale-105 group-hover:rotate-6",
                isHomeHero ? "bg-white text-black shadow-white/25 hidden md:flex" : "bg-black text-white shadow-black/25",
                isHomeHero && "md:bg-white md:text-black"
              )}>
                <img src={Logo} alt="Functory" className={cls("h-5 w-5 object-contain", isHomeHero && "invert md:invert")} />
              </div>
              {/* Mobile logo on home (black version) */}
              {isHomeHero && (
                <div className="relative flex h-9 w-9 items-center justify-center rounded-lg bg-black text-white shadow-lg shadow-black/25 transition-transform duration-300 group-hover:scale-105 group-hover:rotate-6 md:hidden">
                  <img src={Logo} alt="Functory" className="h-5 w-5 object-contain" />
                </div>
              )}
              <span className={cls(
                "font-bold text-lg tracking-tight transition-colors",
                isHomeHero ? "text-black md:text-white group-hover:text-blue-400" : "text-slate-900 group-hover:text-blue-600"
              )}>
                functory<span className="text-blue-600">.</span>
              </span>
            </Link>

            <nav className="hidden md:flex items-center gap-1">
              <NavigationContent mobile={false} onNav={onNav} isHomePage={isHomeHero} />
            </nav>
          </div>

          {/* Actions Area (Droite) */}
          <div className="flex items-center gap-3">
            {!me ? (
              <div className="hidden md:flex items-center gap-3">
                <button
                  onClick={() => startOidc(true)}
                  className={cls(
                    "group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full px-5 py-2 text-sm font-semibold shadow-lg transition-all focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2",
                    isHomeHero
                      ? "bg-white text-black shadow-white/20 hover:bg-blue-500 hover:text-white hover:shadow-blue-400/30"
                      : "bg-slate-900 text-white shadow-slate-200 hover:bg-blue-600 hover:shadow-blue-200"
                  )}
                >
                  <span className="relative">Login / Register</span>
                  <IconLogIn className="w-4 h-4 transition-transform group-hover:translate-x-1" />
                </button>
              </div>
            ) : (
              <>
                {/* -----------------------------
                    DESKTOP TOKEN BADGE
                    - Toujours visible pour les utilisateurs connectés
                    - Cliquable (ouvre TopUp modal) uniquement pour les beta testers
                   ----------------------------- */}
                <div
                  onClick={() => isBetaTester && setTopUpOpen(true)}
                  className={cls(
                    "hidden md:inline-flex relative group items-center gap-2 px-3 py-1.5 rounded-full text-xs transition-all shadow-sm",
                    isHomeHero
                      ? "bg-white/10 border border-white/20"
                      : "bg-slate-50 border border-slate-200",
                    isBetaTester
                      ? isHomeHero
                        ? "hover:bg-white/20 hover:border-emerald-400/50 cursor-pointer"
                        : "hover:bg-white hover:border-emerald-200 cursor-pointer"
                      : "cursor-default"
                  )}
                  title={isBetaTester ? "Click to top up tokens" : "Your token balance"}
                >
                  <div className={cls(
                    "w-1.5 h-1.5 rounded-full bg-emerald-500",
                    isBetaTester && "group-hover:animate-pulse"
                  )} />

                  {/* Affichage principal */}
                  <span className={cls("font-medium", isHomeHero ? "text-white/90" : "text-slate-600")}>
                    {display === "tokens"
                      ? <>{fmtInt(Math.floor(balanceVal))} <span className={isHomeHero ? "text-white/60 font-normal" : "text-slate-400 font-normal"}>Tokens</span></>
                      : tokensText(balanceVal) // Affiche la devise
                    }
                  </span>

                  {/* Tooltip au Hover (seulement si on n'affiche pas déjà les tokens) */}
                  {display !== "tokens" && isDev && (
                    <div className="absolute top-full right-0 mt-2 z-50 hidden group-hover:block w-max">
                       <div className="bg-white px-3 py-2 rounded-lg shadow-xl border border-slate-100 ring-1 ring-black/5 flex items-center gap-2 animate-in fade-in slide-in-from-top-1 duration-200">
                          <div className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                          <span className="text-xs font-medium text-slate-700">
                            {fmtInt(Math.floor(balanceVal))} Tokens
                          </span>
                       </div>
                    </div>
                  )}
                </div>

                {/* User Menu - Hidden on mobile, shown in mobile overlay instead */}
                <div className="hidden md:block">
                <Dropdown label={<span className={cls("font-semibold", isHomeHero ? "text-white" : "text-slate-800")}>{displayHandle}</span>} align="right" isHomePage={isHomeHero}>
                  <div className={cls("px-3 py-2.5 mb-1 rounded-lg border", isHomeHero ? "bg-white/5 border-white/10" : "bg-slate-50/50 border-slate-100/50")}>
                    <div className={cls("text-[10px] uppercase tracking-wider font-bold mb-0.5", isHomeHero ? "text-neutral-500" : "text-slate-400")}>Signed in as</div>
                    <div className={cls("text-sm font-medium truncate", isHomeHero ? "text-white" : "text-slate-700")}>{me.email}</div>
                  </div>
                  <div className="space-y-0.5">
                    {me && (
                      <DropdownItem to={`/u/${(profile?.username || me.user_id)}`} onClick={onNav} icon={User} isHomePage={isHomeHero}>
                        My Profile
                      </DropdownItem>
                    )}
                    <DropdownItem to="/my-favorites" onClick={onNav} icon={IconFavorites} isHomePage={isHomeHero}>My Favorites</DropdownItem>
                    <DropdownItem to="/runs" onClick={onNav} icon={History} isHomePage={isHomeHero}>My Runs</DropdownItem>
                    {isDev && (
                      <DropdownItem to="/my-functions" onClick={onNav} icon={IconMyFunctions} isHomePage={isHomeHero}>
                        My Functions
                      </DropdownItem>
                    )}
                    {isDev && (
                      <DropdownItem to="/my-files" onClick={onNav} icon={IconMyFiles} isHomePage={isHomeHero}>
                        My Files
                      </DropdownItem>
                    )}
                    {isDev && isBetaTester && (
                      <DropdownItem to="/my-saas" onClick={onNav} icon={IconSaas} isHomePage={isHomeHero}>
                        My SaaS
                      </DropdownItem>
                    )}
                    {(isDev || isBetaTester) && (
                      <DropdownItem to="/my-ai-usage" onClick={onNav} icon={Activity} isHomePage={isHomeHero}>
                        My AI Usage
                      </DropdownItem>
                    )}
                    {isDev && (
                      <>
                        <DropdownItem to="/account/transactions" onClick={onNav} icon={CreditCard} isHomePage={isHomeHero}>
                          Transactions
                        </DropdownItem>
                        <DropdownItem to="/account/api-keys" onClick={onNav} icon={Key} isHomePage={isHomeHero}>
                          API Keys
                        </DropdownItem>
                      </>
                    )}
                    <DropdownItem to="/account/settings" onClick={onNav} icon={Settings} isHomePage={isHomeHero}>Settings</DropdownItem>
                  </div>

                  {(me.is_admin) && (
                    <>
                      <div className={cls("my-1.5 border-t", isHomeHero ? "border-white/10" : "border-slate-100")} />
                      <DropdownItem to="/admin" onClick={onNav} icon={Shield} isHomePage={isHomeHero}>Admin</DropdownItem>
                    </>
                  )}

                  <div className={cls("my-1.5 border-t", isHomeHero ? "border-white/10" : "border-slate-100")} />
                  <button
                    onClick={signOut}
                    className={cls("w-full flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors", isHomeHero ? "text-red-400 hover:bg-red-500/10" : "text-red-600 hover:bg-red-50")}
                  >
                    <LogOut className="w-4 h-4" />
                    <span>Sign out</span>
                  </button>
                </Dropdown>
                </div>
              </>
            )}

            {/* Mobile Toggle Button */}
            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              className="md:hidden p-2 text-slate-500 hover:bg-slate-100 rounded-xl transition-colors active:scale-95"
              aria-label="Toggle menu"
            >
              {mobileOpen ? <IconClose className="w-6 h-6 text-slate-900" /> : <IconMenu className="w-6 h-6 text-slate-900" />}
            </button>
          </div>
        </div>
      </header>

      {/* Mobile Menu Overlay */}
      {mounted && createPortal(
        <AnimatePresence>
          {mobileOpen && (
            <div className="fixed inset-0 z-[9999] md:hidden flex flex-col h-[100dvh]">
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.2 }}
                onClick={() => setMobileOpen(false)}
                className="absolute inset-0 bg-slate-900/40 backdrop-blur-sm"
              />
              <motion.div
                initial={{ y: "-100%" }}
                animate={{ y: 0 }}
                exit={{ y: "-100%" }}
                transition={{ type: "spring", damping: 30, stiffness: 300 }}
                className="relative w-full bg-white shadow-2xl rounded-b-3xl overflow-hidden max-h-[85vh] flex flex-col z-10"
              >
                <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-white sticky top-0 z-20">
                  <div className="flex items-center gap-2">
                    <img src={Logo} alt="Logo" className="w-6 h-6" />
                    <span className="font-bold text-lg text-slate-900">Menu</span>
                  </div>
                  <button
                    onClick={() => setMobileOpen(false)}
                    className="p-2 bg-slate-100 rounded-full hover:bg-slate-200 transition-colors"
                  >
                    <IconClose className="w-5 h-5 text-slate-600" />
                  </button>
                </div>

                <div className="p-4 overflow-y-auto overscroll-contain">
                  {me ? (
                    <>
                      {/* Navigation + Account - All merged */}
                      <nav className="flex flex-col gap-1">
                        {/* Main Navigation */}
                        <MobileNavItem to="/catalog" onClick={onNav} icon={IconSearch}>Search</MobileNavItem>

                        {/* Menu Account déroulant */}
                        <Dropdown label="Account" icon={User} mobile>
                          <MobileNavItem to={`/u/${(profile?.username || me.user_id)}`} onClick={onNav} icon={User}>My Profile</MobileNavItem>
                          <MobileNavItem to="/my-favorites" onClick={onNav} icon={IconFavorites}>My Favorites</MobileNavItem>
                          <MobileNavItem to="/runs" onClick={onNav} icon={History}>My Runs</MobileNavItem>
                          {isDev && (
                            <MobileNavItem to="/my-functions" onClick={onNav} icon={IconMyFunctions}>My Functions</MobileNavItem>
                          )}
                          {isDev && (
                            <MobileNavItem to="/my-files" onClick={onNav} icon={IconMyFiles}>My Files</MobileNavItem>
                          )}
                          {isDev && isBetaTester && (
                            <MobileNavItem to="/my-saas" onClick={onNav} icon={IconSaas}>My SaaS</MobileNavItem>
                          )}
                          {(isDev || isBetaTester) && (
                            <MobileNavItem to="/my-ai-usage" onClick={onNav} icon={Activity}>My AI Usage</MobileNavItem>
                          )}
                          {isDev && (
                            <>
                              <MobileNavItem to="/account/transactions" onClick={onNav} icon={CreditCard}>Transactions</MobileNavItem>
                              <MobileNavItem to="/account/api-keys" onClick={onNav} icon={Key}>API Keys</MobileNavItem>
                            </>
                          )}
                        </Dropdown>

                        {/* Menu Explore déroulant */}
                        <Dropdown label="Explore" icon={IconResources} mobile>
                          <MobileNavItem to="/ideas" onClick={onNav} icon={IconIdea}>Ideas Leaderboard</MobileNavItem>
                          {isDev && (
                            <>
                              <MobileNavItem to="/docs/how-to-function" onClick={onNav} icon={IconHowTo}>How to build a function</MobileNavItem>
                              <MobileNavItem to="/docs/sdks" onClick={onNav} icon={IconSDK}>SDKs & API</MobileNavItem>
                              <MobileNavItem to="/api-doc" onClick={onNav} icon={IconDocs}>API Reference</MobileNavItem>
                              <MobileNavItem to="/docs/mcp" onClick={onNav} icon={IconMCP}>MCP Reference</MobileNavItem>
                              <MobileNavItem to="/roadmap" onClick={onNav} icon={IconRoadmap}>Roadmap</MobileNavItem>
                              <MobileNavItem to="/changelog" onClick={onNav} icon={IconChangelog}>Changelog</MobileNavItem>
                              <MobileNavItem to="/pricing" onClick={onNav} icon={IconPricing}>Pricing</MobileNavItem>
                            </>
                          )}
                          <MobileNavItem to="/about" onClick={onNav} icon={IconAbout}>About</MobileNavItem>
                        </Dropdown>

                      </nav>

                      {/* Settings en accès direct en bas */}
                      <div className="mt-2">
                        <MobileNavItem to="/account/settings" onClick={onNav} icon={Settings}>Settings</MobileNavItem>
                      </div>

                      {/* Admin section */}
                      {me.is_admin && (
                        <div className="mt-1">
                          <MobileNavItem to="/admin" onClick={onNav} icon={Shield}>Admin</MobileNavItem>
                        </div>
                      )}

                      {/* Sign Out */}
                      <div className="mt-2 pt-4 border-t border-slate-100">
                        <button onClick={signOut} className="w-full flex items-center justify-center gap-2 px-4 py-3 border border-slate-200 text-red-600 hover:bg-red-50 hover:border-red-100 rounded-xl transition-colors text-sm font-medium">
                          <LogOut className="w-4 h-4" /> Sign Out
                        </button>
                      </div>
                    </>
                  ) : (
                    <>
                      {/* Navigation for non-logged users */}
                      <nav className="flex flex-col gap-1 mb-6">
                        <MobileNavItem to="/catalog" onClick={onNav} icon={IconSearch}>Search</MobileNavItem>
                        <MobileNavItem to="/ideas" onClick={onNav} icon={IconIdea}>Ideas Leaderboard</MobileNavItem>
                        <MobileNavItem to="/pricing" onClick={onNav} icon={IconPricing}>Pricing</MobileNavItem>
                        <MobileNavItem to="/about" onClick={onNav} icon={IconAbout}>About</MobileNavItem>
                      </nav>

                      <button
                        onClick={() => startOidc(true)}
                        className="w-full py-3 rounded-xl bg-blue-600 text-white font-semibold shadow-lg shadow-blue-200 active:scale-95 transition-all flex items-center justify-center gap-2"
                      >
                        <IconLogIn className="w-4 h-4" />
                        Login / Register
                      </button>
                    </>
                  )}
                </div>
              </motion.div>
            </div>
          )}
        </AnimatePresence>,
        document.body
      )}

      {/* Top Up Modal */}
      <TopUpModal
        open={topUpOpen}
        onClose={() => {
          setTopUpOpen(false);
          refetchTokens?.();
        }}
      />
    </>
  );
}