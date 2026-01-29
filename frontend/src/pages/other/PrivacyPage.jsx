// src/pages/PrivacyPage.jsx
import React from "react";
import { Page } from "@/App";

const LAST_UPDATED = "2025-10-11";

function Badge({ children }) {
  return (
    <span className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide bg-neutral-100 text-neutral-700 ring-1 ring-neutral-200">
      {children}
    </span>
  );
}

function Section({ id, title, children, badge }) {
  return (
    <section
      id={id}
      className="rounded-2xl p-6 md:p-8 flex flex-col gap-4 bg-white border border-transparent shadow-sm hover:shadow-md transition-shadow"
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-xl font-medium">{title}</h2>
        {badge ? <Badge>{badge}</Badge> : null}
      </div>
      <div className="prose prose-neutral max-w-none text-sm md:text-[15px] leading-6">
        {children}
      </div>
    </section>
  );
}

export default function PrivacyPage() {
  return (
    <Page title="Privacy" hideHeader>
      <div className="text-black space-y-10">
        {/* Hero */}
        <header className="space-y-3">
          <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">
            Privacy Policy — Functory
          </h1>
          <p className="max-w-3xl text-sm md:text-base text-neutral-600">
            This Privacy Policy explains how Functory collects, uses, shares, and safeguards information
            about you when you visit our site, create an account, publish functions, or execute them via
            our UI, API, or SDKs. <br />
            <span className="text-neutral-500">Last updated: {LAST_UPDATED}</span>
          </p>
        </header>

        {/* TOC */}
        <section className="rounded-2xl p-6 md:p-8 bg-white border border-transparent shadow-sm">
          <h2 className="text-lg font-medium mb-3">Contents</h2>
          <nav className="grid md:grid-cols-2 gap-2 text-sm">
            {[
              ["who", "1. Who we are & scope"],
              ["roles", "2. Roles (controller vs. processor)"],
              ["data", "3. Information we collect"],
              ["sources", "4. Sources of information"],
              ["uses", "5. How we use information (purposes)"],
              ["legal", "6. Legal bases (GDPR/UK GDPR)"],
              ["share", "7. How we share information"],
              ["ads", "8. Cookies, analytics & marketing"],
              ["ai", "9. AI/ML usage & training"],
              ["xfer", "10. International transfers"],
              ["security", "11. Security"],
              ["retention", "12. Retention"],
              ["choices", "13. Your choices & rights"],
              ["children", "14. Children"],
              ["signals", "15. Do Not Track & GPC"],
              ["links", "16. Third-party links & integrations"],
              ["changes", "17. Changes to this policy"],
              ["contact", "18. Contact"],
              ["region", "Appendix — Region-specific disclosures"],
            ].map(([id, label]) => (
              <a
                key={id}
                href={`#${id}`}
                className="text-neutral-700 hover:text-black underline underline-offset-4"
              >
                {label}
              </a>
            ))}
          </nav>
        </section>

        <Section id="who" title="1. Who we are & scope" badge="Overview">
          <p>
            “Functory” is a platform to publish, discover, and run executable functions (“Functions”).
            This policy covers visitors, registered users, creators who publish Functions (“Creators”), and
            users who run Functions (“Runners/Executants”).
          </p>
          <p>
            Data controller: <em>TODO: Legal entity name</em> (“we”, “us”). Address: <em>TODO: full address</em>. Email:
            <em> privacy@yourdomain.example</em>. If you are in the EEA/UK, add: <em>TODO: EU/UK representative</em>.
          </p>
          <p className="text-neutral-700">
            Alpha note: Functory is currently in <strong>Alpha</strong>; features and data flows may evolve. We aim to
            notify you of material changes (see section 17).
          </p>
        </Section>

        <Section id="roles" title="2. Roles (controller vs. processor)" badge="Data roles">
          <ul>
            <li>
              <strong>Controller (we decide the “why” & “how”):</strong> account/profile data, authentication,
              billing/tokens, platform security logs, marketplace discovery metadata, support & abuse handling,
              payouts KYC/AML (with providers), aggregate analytics.
            </li>
            <li>
              <strong>Processor (we operate on your instructions):</strong> inputs you send to a Function, intermediate
              artifacts, outputs, and execution logs tied to that run. Creators may be independent controllers for
              data they ask you to supply to their Functions. In such cases, we act as their processor/sub-processor.
            </li>
            <li>
              We offer a <strong>Data Processing Addendum (DPA)</strong> on request. <em>TODO: link/email to request DPA.</em>
            </li>
          </ul>
        </Section>

        <Section id="data" title="3. Information we collect" badge="Categories">
          <ul>
            <li>
              <strong>Account & profile:</strong> name/alias, username, password hash, email, optional avatar,
              organization, roles, preferences, audit trails.
            </li>
            <li>
              <strong>Usage & device data:</strong> logs (IP, timestamps, user agent, referrer, pages/API routes),
              approximate location derived from IP, crash/diagnostic events.
            </li>
            <li>
              <strong>Function content:</strong> code, metadata (title, tags, descriptions, versions), schemas, pricing,
              visibility (public/private).
            </li>
            <li>
              <strong>Execution data:</strong> inputs, outputs, intermediate logs (including SSE), runtime metrics
              (duration, CPU/RAM quotas, status), and <strong>artifacts</strong> exchanged via presigned links (e.g., S3/MinIO).
            </li>
            <li>
              <strong>Payments & payouts:</strong> limited billing identifiers, token purchases, invoices/receipts;
              payout KYC/AML information via payment partners (we typically do not store full card details).
            </li>
            <li>
              <strong>Communications:</strong> support tickets, feedback, abuse reports, marketing preferences.
            </li>
            <li>
              <strong>Cookies & similar:</strong> session cookies, auth state, CSRF tokens, preference cookies; see section 8.
            </li>
          </ul>
          <p className="text-neutral-700">
            <strong>Sensitive data:</strong> do not submit special categories (e.g., health, biometrics) unless your
            agreement with us explicitly permits it and you comply with applicable laws.
          </p>
        </Section>

        <Section id="sources" title="4. Sources of information" badge="Sources">
          <ul>
            <li><strong>Directly from you</strong> (forms, API requests, uploads, CLI/SDK activity).</li>
            <li><strong>Automatically</strong> (cookies, telemetry, runtime logs, security systems).</li>
            <li>
              <strong>From third parties</strong> (auth providers, payment processors, anti-fraud services, and—if you
              connect them—repositories, storage, or cloud accounts).
            </li>
          </ul>
        </Section>

        <Section id="uses" title="5. How we use information (purposes)" badge="Purposes">
          <ul>
            <li>Provide and operate the platform (publish, discover, and execute Functions).</li>
            <li>Authenticate users; manage tokens, pricing, and billing; process payouts.</li>
            <li>Measure usage, performance, reliability; fix bugs; improve UX and security.</li>
            <li>Show public metadata for marketplace discovery (e.g., title, tags, run counts).</li>
            <li>Communicate with you (service messages, updates, support, marketing where permitted).</li>
            <li>Comply with law (tax, accounting, anti-fraud/abuse) and enforce our Terms.</li>
          </ul>
        </Section>

        <Section id="legal" title="6. Legal bases (GDPR/UK GDPR)" badge="Lawful basis">
          <ul>
            <li><strong>Contract</strong> — to provide requested services and features.</li>
            <li><strong>Legitimate interests</strong> — to secure, improve, and operate the platform efficiently.</li>
            <li><strong>Consent</strong> — for non-essential cookies/marketing where required.</li>
            <li><strong>Legal obligation</strong> — tax, accounting, KYC/AML, compliance requests.</li>
          </ul>
        </Section>

        <Section id="share" title="7. How we share information" badge="Disclosures">
          <ul>
            <li>
              <strong>Service providers / subprocessors:</strong> cloud hosting, storage (e.g., S3/MinIO), logging,
              payments, KYC/AML, email delivery, analytics, customer support.
            </li>
            <li>
              <strong>Creators & Runners:</strong> when you run a Function, your inputs may be visible to the Function
              owner as needed to operate and improve that Function. Results may be stored for debugging and billing.
            </li>
            <li>
              <strong>Legal & safety:</strong> to comply with law, enforce our Terms, protect rights, security, or users.
            </li>
            <li>
              <strong>Business transfers:</strong> merger, acquisition, or asset sale (with safeguards).
            </li>
          </ul>
          <p className="text-neutral-700">
            We do <strong>not sell</strong> personal information and we do <strong>not “share”</strong> it for cross-context
            behavioral advertising as defined by the CPRA.
          </p>
        </Section>

        <Section id="ads" title="8. Cookies, analytics & marketing" badge="Cookies">
          <p>
            We use essential cookies for authentication and security (non-optional). We may use analytics (e.g.,
            aggregated usage metrics) to understand product performance. Where required, we request consent before
            setting non-essential cookies. You can manage preferences in your browser and—where available—our cookie
            banner.
          </p>
          <ul>
            <li><strong>Essential:</strong> auth/session, CSRF, load-balancing, fraud prevention.</li>
            <li><strong>Functional:</strong> preferences (e.g., language, theme).</li>
            <li><strong>Analytics:</strong> usage trends, product improvement (aggregated/pseudonymized).</li>
            <li><strong>Marketing:</strong> emails about new features only with consent where required; opt out anytime.</li>
          </ul>
        </Section>

        <Section id="ai" title="9. AI/ML usage & training" badge="AI">
          <ul>
            <li>
              We <strong>do not</strong> use your <strong>private code</strong> or <strong>private execution data</strong> to train models without your
              consent.
            </li>
            <li>
              Public Functions and their <strong>non-personal, aggregated</strong> performance signals (e.g., run counts,
              success rates) may inform ranking/discovery and product quality metrics.
            </li>
            <li>
              If we introduce optional AI features that require training on your data, we will provide clear controls.
            </li>
          </ul>
        </Section>

        <Section id="xfer" title="10. International transfers" badge="Transfers">
          <p>
            We may process data in countries other than your own. Where required, we rely on appropriate safeguards,
            such as the European Commission’s <strong>Standard Contractual Clauses (SCCs)</strong> or UK addendum/IDTA. If we
            use U.S. providers certified under applicable frameworks (e.g., EU-U.S. Data Privacy Framework), we may
            rely on that certification where appropriate.
          </p>
          <p><em>TODO: Provide a list of key hosting regions/subprocessors upon request or in a public page.</em></p>
        </Section>

        <Section id="security" title="11. Security" badge="Safeguards">
          <ul>
            <li>
              We apply reasonable technical and organizational measures (isolation of executions, presigned link
              controls, access management, logging, encryption in transit, and—where configured—at rest).
            </li>
            <li>
              No method is 100% secure. Report suspected vulnerabilities to <em>security@yourdomain.example</em>.
            </li>
          </ul>
        </Section>

        <Section id="retention" title="12. Retention" badge="Data lifecycle">
          <ul>
            <li>
              We keep personal data only as long as necessary for the purposes described, including legal/accounting
              obligations. Execution artifacts may be subject to <strong>quotas</strong> and <strong>retention windows</strong>, after which
              they may be purged.
            </li>
            <li>
              You can request deletion of your account; some records may be retained as required by law or for
              legitimate interests (fraud prevention, security).
            </li>
          </ul>
        </Section>

        <Section id="choices" title="13. Your choices & rights" badge="Rights">
          <p>
            Depending on your location, you may have rights to access, correct, delete, restrict, object to, or port
            your personal data, and to withdraw consent where we rely on consent.
          </p>
          <ul>
            <li>
              <strong>How to exercise:</strong> email <em>privacy@yourdomain.example</em>. We may need to verify your identity.
            </li>
            <li>
              <strong>Marketing:</strong> opt out via email footer or in your account (if available).
            </li>
            <li>
              <strong>Cookies:</strong> adjust browser settings and use our consent tools where offered.
            </li>
          </ul>
        </Section>

        <Section id="children" title="14. Children" badge="Under 13/16">
          <p>
            The service is not directed to children under 13 (or the age of digital consent in your jurisdiction).
            Do not use Functory if you are under that age. If we learn we processed such data, we will delete it.
          </p>
        </Section>

        <Section id="signals" title="15. Do Not Track & Global Privacy Control (GPC)" badge="Signals">
          <p>
            Some browsers offer Do Not Track (DNT) or Global Privacy Control (GPC). While there is no uniform DNT
            standard, we honor GPC signals where required by law, particularly for cookies deemed “selling” or
            “sharing” in certain jurisdictions (which we do not engage in; see section 7).
          </p>
        </Section>

        <Section id="links" title="16. Third-party links & integrations" badge="3rd parties">
          <p>
            Functory may link to or integrate with third-party services (e.g., payment providers, code repositories,
            storage). Their privacy practices are governed by their policies. Review them carefully before enabling
            integrations or submitting data.
          </p>
        </Section>

        <Section id="changes" title="17. Changes to this policy" badge="Updates">
          <p>
            We may modify this Policy from time to time. We will update the “Last updated” date and, for material
            changes, provide additional notice (e.g., in-product banner or email).
          </p>
        </Section>

        <Section id="contact" title="18. Contact" badge="Support">
          <p>
            Questions or requests about privacy? Contact our privacy team / DPO:<br />
            <strong>Email:</strong> <em>privacy@yourdomain.example</em><br />
            <strong>Mailing address:</strong> <em>TODO: Legal entity & full address</em>
          </p>
        </Section>

        <Section id="region" title="Appendix — Region-specific disclosures" badge="Jurisdictions">
          <h3>EEA/UK</h3>
          <ul>
            <li>
              You have rights under GDPR/UK GDPR: access, rectification, erasure, restriction, portability, objection,
              and the right to lodge a complaint with your supervisory authority. If we rely on consent, you can
              withdraw it at any time.
            </li>
            <li>
              For international transfers, we use appropriate safeguards (see section 10). Contact us for a copy of
              relevant SCCs subject to redactions.
            </li>
          </ul>
          <h3>California (CPRA)</h3>
          <ul>
            <li>
              We do <strong>not sell</strong> or “share” your personal information for cross-context behavioral advertising.
            </li>
            <li>
              Rights: know/access, delete, correct, portability, limit use of sensitive information (where applicable),
              and freedom from discrimination for exercising your rights.
            </li>
            <li>
              Categories collected (examples): identifiers (name, email, IP), commercial info (token purchases),
              internet activity (logs), inferences (high-level usage cohorts). Sources/purposes/disclosures correspond
              to sections 4–7 above.
            </li>
          </ul>
          <h3>Brazil (LGPD)</h3>
          <ul>
            <li>
              Legal bases include consent, contract, legitimate interest, and legal obligation. You may request
              confirmation of processing, access, correction, anonymization/blocking/deletion, portability,
              information about shared use, and revocation of consent.
            </li>
          </ul>
          <h3>Canada (PIPEDA)</h3>
          <ul>
            <li>
              We process personal information with your knowledge and consent, except where permitted otherwise by law.
              You may request access and correction of your personal information.
            </li>
          </ul>
          <h3>Singapore/Other APAC (PDPA, etc.)</h3>
          <ul>
            <li>
              We collect, use, and disclose personal data for reasonable purposes you would expect in the context of
              our services, and obtain consent where required. You may request access and correction consistent with
              local law.
            </li>
          </ul>
        </Section>

        <p className="text-xs md:text-sm text-neutral-600">
          This privacy policy is intended to be globally understandable. Local laws may grant additional rights.
          Nothing here limits rights you have under applicable law. <br />
          <span className="text-neutral-500">
            Tip for Creators: if you process end-user personal data via your Functions, ensure your own privacy notice
            covers that processing and that you have a lawful basis.
          </span>
        </p>
      </div>
    </Page>
  );
}
