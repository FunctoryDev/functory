// routes.ssr.js

// Associe chaque route aux modules lazy à précharger pour éviter les fallbacks SSR.
 export const routeImporters = [
   { re: /^\/$/, importers: [() => import("./pages/Home")] },
   { re: /^\/catalog(?:\/|$)/, importers: [() => import("./pages/CatalogPage")] },
   { re: /^\/functions\/[^/]+$/, importers: [() => import("./pages/FunctionPageWrapper.jsx")] },
   { re: /^\/f\/[^/]+$/, importers: [() => import("./pages/FunctionPageWrapper.jsx")] },
   { re: /^\/editor(?:\/|$)/, importers: [() => import("./pages/EditorPage")] },
   { re: /^\/publish(?:\/|$)/, importers: [() => import("./pages/PublishPage")] },
   { re: /^\/runs(?:\/|$)/, importers: [() => import("./pages/account/RunsPage")] },
   { re: /^\/account\/api-keys(?:\/|$)/, importers: [() => import("./pages/AccountPage")] },
   { re: /^\/pricing(?:\/|$)/, importers: [() => import("./pages/other/PricingPage")] },
   { re: /^\/about(?:\/|$)/, importers: [() => import("./pages/other/AboutPage")] },
   { re: /^\/changelog(?:\/|$)/, importers: [() => import("./pages/other/ChangelogPage")] },
   { re: /^\/legal\/terms$/, importers: [() => import("./pages/other/TermsPage")] },
   { re: /^\/legal\/privacy$/, importers: [() => import("./pages/other/PrivacyPage")] },
   { re: /^\/contact$/, importers: [() => import("./pages/other/ContactPage")] },
   { re: /^\/account\/transactions$/, importers: [() => import("./pages/account/TransactionsPage")] },
   { re: /^\/u\/[^/]+$/, importers: [() => import("./pages/ProfilePage")] },
   { re: /^\/admin(?:\/|$)/, importers: [() => import("./pages/other/AdminPage")] },
   { re: /^\/admin\/waitlist$/, importers: [() => import("./pages/other/admin/AdminWaitlistPage")] },
   { re: /^\/account\/settings$/, importers: [() => import("./pages/account/SettingsPage.jsx")] },
   { re: /^\/docs\/how-to-function$/, importers: [() => import("./pages/other/HowToFunctionPage")] },
   { re: /^\/ideas$/, importers: [() => import("./pages/IdeasPage/index.jsx")] },
   { re: /^\/articles$/, importers: [() => import("./pages/articles/ArticlesIndexPage.jsx")] },
   { re: /^\/articles\/[^/]+$/, importers: [() => import("./pages/articles/ArticleDetailPage.jsx")] },
 ];
 
 export function importersForPath(pathname) {
   for (const r of routeImporters) {
     if (r.re.test(pathname)) return r.importers;
   }
   return [];
 }
