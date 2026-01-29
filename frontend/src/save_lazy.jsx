const WaitlistPage = React.lazy(() => import("./pages/WaitlistPage"));
// NOTE: Les pages sont chargées en lazy pour éviter un cycle d'import avec les helpers exportés ci-dessous.
const Home = React.lazy(() => import("./pages/Home"));
const CatalogPage = React.lazy(() => import("./pages/CatalogPage"));
const FunctionDetailPage = React.lazy(() => import("./pages/FunctionPageWrapper.jsx"));
const PublishPage = React.lazy(() => import("./pages/PublishPage"));
const AccountPage = React.lazy(() => import("./pages/AccountPage"));
const RunsPage = React.lazy(() => import("./pages/account/RunsPage"));
const EditorPage = React.lazy(() => import("./pages/EditorPage"));
import PricingPage from "./pages/other/PricingPage";
const AboutPage = React.lazy(() => import("./pages/other/AboutPage"));
const ChangelogPage = React.lazy(() => import("./pages/other/ChangelogPage"));
const TermsPage = React.lazy(() => import("./pages/other/TermsPage"));
const PrivacyPage = React.lazy(() => import("./pages/other/PrivacyPage"));
const ContactPage = React.lazy(() => import("./pages/other/ContactPage"));
const TransactionsPage = React.lazy(() => import("./pages/account/TransactionsPage"));
const ProfilePage = React.lazy(() => import("./pages/ProfilePage"));
const AdminPage = React.lazy(() => import("./pages/AdminPage"));
const AdminWaitlistPage = React.lazy(() => import("./pages/other/admin/AdminWaitlistPage"));
const SettingsPage = React.lazy(() => import("./pages/account/SettingsPage.jsx"));
const HowToFunctionPage = React.lazy(() => import("./pages/other/HowToFunctionPage"));
const IdeasPage = React.lazy(() => import("./pages/IdeasPage/index.jsx"));
const ArticlesIndexPage = React.lazy(() => import("./pages/articles/ArticlesIndexPage.jsx"));
const ArticleDetailPage = React.lazy(() => import("./pages/articles/ArticleDetailPage.jsx"));


<Routes location={location}>
          <Route path="/" element={
            <Suspense fallback={<PageSpinner label="Loading…" />}>
              <Home />
            </Suspense>
          } />
          <Route path="/catalog" element={
            <Suspense fallback={<PageSpinner label="Loading…" />}>
              <CatalogPage />
            </Suspense>
          } />
          <Route path="/functions/:id" element={
            <Suspense fallback={<PageSpinner label="Loading…" />}>
              <FunctionDetailPage />
            </Suspense>
          } />
          <Route path="/editor" element={
            <AuthGate>
              <Suspense fallback={<PageSpinner label="Loading…" />}>
                <EditorPage />
              </Suspense>
            </AuthGate>
          } />
          <Route path="/editor/:pid" element={
            <AuthGate>
              <Suspense fallback={<PageSpinner label="Loading…" />}>
                <EditorPage />
              </Suspense>
            </AuthGate>
          } />
          <Route path="/publish" element={
            <AuthGate>
              <Suspense fallback={<PageSpinner label="Loading…" />}>
                <PublishPage />
              </Suspense>
            </AuthGate>
          } />
          <Route path="/runs" element={
            <Suspense fallback={<PageSpinner label="Loading…" />}>
              <RunsPage />
            </Suspense>
          } />
          <Route path="/account/api-keys" element={
            <AuthGate>
              <Suspense fallback={<PageSpinner label="Loading…" />}>
                <AccountPage />
              </Suspense>
            </AuthGate>
          } />
          <Route path="/waitlist" element={<WaitlistGate />} />
          <Route path="/auth/callback" element={<AuthCallback />} />
          <Route
            path="/pricing"
            element={<PricingPage />}
          />
          <Route path="/changelog/:year/:month/:day" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading update…</div>}>
              <ChangelogEntryPage />
            </Suspense>
          } />
          <Route path="/about" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <AboutPage />
            </Suspense>
          } />
          <Route path="/changelog" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <ChangelogPage />
            </Suspense>
          } />
          <Route path="/legal/terms" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <TermsPage />
            </Suspense>
          } />
          <Route path="/legal/privacy" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <PrivacyPage />
            </Suspense>
          } />
          <Route path="/contact" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <ContactPage />
            </Suspense>
          } />

          <Route path="/account/transactions" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <TransactionsPage />
            </Suspense>
          } />
          <Route path="/f/:slug" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <FunctionDetailPage />
            </Suspense>
          } />
          <Route
            path="/u/:handle"
            element={
              <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading profile…</div>}>
                <ProfilePage />
              </Suspense>
            }
          />
          <Route path="/admin" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading admin…</div>}>
              <AdminPage />
            </Suspense>
          } />
          <Route path="/admin/waitlist" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading admin…</div>}>
              <AdminWaitlistPage />
            </Suspense>
          } />
          <Route path="/account/settings" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <SettingsPage />
            </Suspense>
          } />
          {/* OpenAPI YAML → redirection côté client vers le backend */}
          <Route path="/openapi.yaml" element={<RedirectToBackend to="/v0/openapi.yaml" />} />
          {/* (optionnel si tu veux aussi un alias JSON côté front) */}
          {/* <Route path="/openapi.json" element={<RedirectToBackend to="/v0/openapi.json" />} /> */}
          <Route path="/docs/how-to-function" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <HowToFunctionPage />
            </Suspense>
          } />
          <Route path="/ideas" element={
            <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-slate-600">Loading…</div>}>
              <IdeasPage />
            </Suspense>
          } />
          <Route path="/articles" element={
            <Suspense fallback={<PageSpinner label="Loading…" />}>
              <ArticlesIndexPage />
            </Suspense>
          } />
          <Route path="/articles/:slug" element={
            <Suspense fallback={<PageSpinner label="Loading…" />}>
              <ArticleDetailPage />
            </Suspense>
          } />

        </Routes>