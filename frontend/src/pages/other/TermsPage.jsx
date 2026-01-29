// src/pages/TermsPage.jsx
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

export default function TermsPage() {
  return (
    <Page title="Terms" hideHeader>
      <div className="text-black space-y-10">
        {/* Hero */}
        <header className="space-y-3">
          <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">
            Terms of Service — Functory
          </h1>
          <p className="max-w-3xl text-sm md:text-base text-neutral-600">
            This is the agreement between you and Functory covering access to the platform,
            publication of Functions, and their execution via UI, API, or SDKs. <br />
            <span className="text-neutral-500">Last updated: {LAST_UPDATED}</span>
          </p>
          <p className="text-xs md:text-sm text-neutral-500">
            This template is designed for global use. It includes region-specific carve-outs so it can
            be applied in multiple jurisdictions. Replace the TODO fields with your company details and
            have local counsel review before launch.
          </p>
        </header>

        {/* Table of Contents */}
        <section className="rounded-2xl p-6 md:p-8 bg-white border border-transparent shadow-sm">
          <h2 className="text-lg font-medium mb-3">Contents</h2>
          <nav className="grid md:grid-cols-2 gap-2 text-sm">
            {[
              ["acceptance", "1. Acceptance & Definitions"],
              ["eligibility", "2. Eligibility & Account"],
              ["marketplace", "3. Marketplace: Creators & Runners"],
              ["publishing", "4. Publishing, Versions & Visibility"],
              ["billing", "5. Tokens, Pricing & Billing"],
              ["payouts", "6. Creator Payouts, Taxes & KYC"],
              ["acceptable_use", "7. Acceptable Use & Prohibited Content"],
              ["io", "8. Files, Storage, Logs & Confidentiality"],
              ["ip", "9. Intellectual Property & Licenses"],
              ["oss", "10. Open-Source & Third Parties"],
              ["privacy", "11. Privacy & Data Processing"],
              ["security", "12. Security, Reporting & Disclosure"],
              ["changes", "13. Service Changes & Updates to Terms"],
              ["termination", "14. Suspension & Termination"],
              ["liability", "15. Disclaimers, Liability & Indemnification"],
              ["export", "16. Export Controls & Sanctions"],
              ["law", "17. Governing Law & Venue"],
              ["misc", "18. Miscellaneous"],
              ["contact", "19. Contact & Notices"],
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

        <Section id="acceptance" title="1. Acceptance & Definitions" badge="Agreement">
          <p>
            These Terms of Service (“<strong>Terms</strong>”) govern your access to and use of Functory, a platform to
            publish, discover, and run executable software functions (“<strong>Functions</strong>”). By creating an
            account, publishing a Function, or running one, you agree to these Terms.
          </p>
          <ul>
            <li>
              <strong>Functory</strong>: the site, APIs, and services operated by <em>TODO: legal entity</em> (“<strong>we</strong>”, “<strong>us</strong>”).
            </li>
            <li>
              <strong>Creator</strong>: a user who publishes a Function (code, metadata, schemas, pricing).
            </li>
            <li>
              <strong>Runner</strong>: a user who executes a Function via the UI, API, or SDK.
            </li>
            <li>
              <strong>Tokens</strong>: Functory-internal usage credits (billing units), not currency or securities.
            </li>
            <li>
              <strong>Execution</strong>: invocation of a Function, including SSE logs, artifacts, and outputs.
            </li>
            <li>
              <strong>Artifacts</strong>: files consumed/produced during Executions, exchanged via presigned links
              (e.g., S3/MinIO).
            </li>
            <li>
              <strong>Marketplace</strong>: the public catalog of Functions available for discovery and execution.
            </li>
          </ul>
          <p className="text-neutral-700">
            <strong>Alpha notice.</strong> Functory is currently in <strong>Alpha</strong>. The service is provided “as is,” may
            contain bugs, and may be interrupted. Do not use it for safety-critical or highly sensitive workloads.
          </p>
        </Section>

        <Section id="eligibility" title="2. Eligibility & Account" badge="Account">
          <ul>
            <li>You must have legal capacity to contract. Business and professional use is recommended.</li>
            <li>You’re responsible for your account information, credential security, and all actions under your account.</li>
            <li>Usernames may be subject to uniqueness rules and limited update frequency.</li>
            <li>
              If you sign up on behalf of an organization, you represent you have authority to bind that organization.
            </li>
            <li>We may refuse, suspend, or reclaim usernames that impersonate, infringe, or mislead.</li>
          </ul>
        </Section>

        <Section id="marketplace" title="3. Marketplace: Creators & Runners" badge="Marketplace">
          <h3>Creators</h3>
          <ul>
            <li>You represent you own or have rights to the code, data, and materials in your Functions.</li>
            <li>
              You define <strong>monetization</strong> (e.g., fixed tokens per call, tokens per compute-second, creator/platform split).
            </li>
            <li>
              You agree that certain <strong>metadata</strong> (title, tags, description, run counts, rating) may be publicly displayed.
            </li>
            <li>
              Your Functions must not include <strong>malware</strong>, unauthorized mining, spam, or rights-infringing content.
            </li>
          </ul>
          <h3>Runners</h3>
          <ul>
            <li>You are responsible for the inputs you supply and how you use outputs.</li>
            <li>Creators may impose execution licenses or additional use restrictions.</li>
            <li>Usage, rate, or resource limits may apply (e.g., CPU/RAM/time caps).</li>
          </ul>
        </Section>

        <Section id="publishing" title="4. Publishing, Versions & Visibility" badge="Publishing">
          <ul>
            <li>
              <strong>Published versions are immutable</strong> (code and metadata are frozen). Fixes require a new version.
            </li>
            <li>
              <strong>Published pricing is reduce-only</strong> for that version (no retroactive increases).
            </li>
            <li>
              Visibility can be <strong>private</strong> (restricted access) or <strong>public</strong> (catalog). Public Functions must
              be documented and runnable without undisclosed internal configuration.
            </li>
            <li>
              We may <strong>de-list or hide</strong> Functions that violate these Terms or applicable law.
            </li>
          </ul>
        </Section>

        <Section id="billing" title="5. Tokens, Pricing & Billing" badge="Billing">
          <ul>
            <li>
              <strong>Tokens</strong> are prepaid credits used to execute Functions. They have no monetary value outside
              Functory, earn no interest, and are not financial instruments.
            </li>
            <li>
              An Execution may combine a <strong>fixed price</strong> (per call) and a <strong>variable price</strong> (per compute-second).
            </li>
            <li>
              Consumption may be <strong>deducted progressively</strong> during Execution (startup, compute time, artifact ops).
            </li>
            <li>
              Fiat payments are handled by third-party providers (e.g., payment processors). Taxes may apply.
            </li>
            <li>
              <strong>Refunds</strong>: unless legally required, consumed Tokens are non-refundable. If an incident is attributable
              to Functory, we may grant goodwill credits at our discretion.
            </li>
            <li>
              In case of <strong>chargebacks</strong>, fraud, or unpaid invoices, we may suspend access and invalidate Tokens.
            </li>
          </ul>
        </Section>

        <Section id="payouts" title="6. Creator Payouts, Taxes & KYC" badge="Payouts">
          <ul>
            <li>
              The <strong>creator/platform split</strong> applies to each Execution (e.g., <em>creator_share_pct/platform_share_pct</em>).
              Amounts accrue and are paid out on a reasonable schedule.
            </li>
            <li>
              We may require <strong>KYC/AML</strong> information and tax documentation before payouts.
            </li>
            <li>
              You are responsible for your <strong>tax obligations</strong>. We may collect or remit taxes where required by law.
            </li>
            <li>
              We may withhold amounts in case of disputes, suspected fraud, or user claims.
            </li>
          </ul>
        </Section>

        <Section id="acceptable_use" title="7. Acceptable Use & Prohibited Content" badge="Policy">
          <p>Prohibited, without limitation:</p>
          <ul>
            <li>Malware, botnets, unauthorized crypto-mining, DDoS, port scans, spam, fraud, unauthorized access.</li>
            <li>Illegal content, defamation, hate, explicit sexual content, exploitation of minors.</li>
            <li>Processing personal data without a lawful basis; IP infringement (copyright, trademarks, trade secrets).</li>
            <li>Functions to bypass security, scrape at scale against robots.txt, or violate third-party terms.</li>
            <li>Use in <strong>safety-critical</strong> contexts without written approval (healthcare, aviation, etc.).</li>
          </ul>
        </Section>

        <Section id="io" title="8. Files, Storage, Logs & Confidentiality" badge="I/O">
          <ul>
            <li>
              <strong>Artifacts</strong> are exchanged via <strong>presigned links</strong> (e.g., S3/MinIO). Handle links carefully and
              expire/revoke them when no longer needed.
            </li>
            <li>
              <strong>Logs</strong> (SSE and final) and execution metadata (duration, status, errors) may be stored for debugging,
              billing, and service improvement.
            </li>
            <li>
              You are responsible for <strong>encrypting</strong> and <strong>pseudonymizing</strong> sensitive data before submission.
            </li>
            <li>
              We may set <strong>quotas</strong>, <strong>retention windows</strong>, and perform <strong>purges</strong> of inactive artifacts with reasonable
              notice where feasible.
            </li>
          </ul>
        </Section>

        <Section id="ip" title="9. Intellectual Property & Licenses" badge="IP">
          <ul>
            <li>
              You retain rights in your <strong>Functions</strong>. By publishing, you grant us a worldwide, non-exclusive,
              transferable, sublicensable license <strong>limited to operating the platform</strong>: host, store, catalog,
              and execute your Function at Runners’ request.
            </li>
            <li>
              For each Runner, you grant an <strong>execution license</strong> limited to permitted uses (public/private settings,
              pricing, and restrictions you configure).
            </li>
            <li>
              Functory’s trademarks, logos, and UI remain our property. No confusing or unauthorized use.
            </li>
            <li>
              <strong>Feedback</strong>: you grant us a royalty-free license to use suggestions to improve the service.
            </li>
          </ul>
        </Section>

        <Section id="oss" title="10. Open-Source & Third Parties" badge="Third-party">
          <ul>
            <li>
              Functions may include <strong>open-source dependencies</strong>. You must comply with their licenses
              (e.g., MIT, Apache-2.0, GPL family).
            </li>
            <li>
              Some capabilities (payments, storage, compute, logging, email) rely on <strong>third-party providers</strong>.
              Their terms and privacy policies apply as well.
            </li>
          </ul>
        </Section>

        <Section id="privacy" title="11. Privacy & Data Processing" badge="Privacy">
          <ul>
            <li>
              We process personal data for authentication, billing/tokens, fraud prevention, support, and improvement.
              See our separate <strong>Privacy Policy</strong>.
            </li>
            <li>
              We <strong>do not</strong> use your <strong>private code</strong> or <strong>private execution data</strong> to train models without consent.
              Public Functions may feed <strong>aggregated</strong> signals (e.g., trends) for discovery/quality.
            </li>
            <li>
              If you process end-user personal data via a Function, you are the <strong>controller</strong> for that processing
              and must have a lawful basis. A <strong>Data Processing Addendum</strong> is available on request.
            </li>
          </ul>
        </Section>

        <Section id="security" title="12. Security, Reporting & Disclosure" badge="Security">
          <ul>
            <li>
              We apply reasonable measures (execution isolation, presigned link controls, quotas, access management).
              No system is perfectly secure.
            </li>
            <li>
              Report suspected vulnerabilities to <em>security@functory.dev</em> and follow <strong>responsible disclosure</strong>.
            </li>
            <li>
              We may suspend a Function that threatens platform security or integrity.
            </li>
          </ul>
        </Section>

        <Section id="changes" title="13. Service Changes & Updates to Terms" badge="Updates">
          <ul>
            <li>
              We may change the service (UI, APIs, SDKs, pricing, limits) and these Terms. For material changes,
              we’ll provide <strong>reasonable notice</strong> where feasible.
            </li>
            <li>
              Continued use after the effective date constitutes acceptance of the updated Terms.
            </li>
          </ul>
        </Section>

        <Section id="termination" title="14. Suspension & Termination" badge="Account">
          <ul>
            <li>
              You may stop using the service at any time. Some records may persist for compliance, billing, or fraud
              prevention.
            </li>
            <li>
              We may suspend/terminate for violations, security risks, fraud, non-payment, or lawful requests.
            </li>
            <li>
              Upon termination, access is revoked; short <strong>retrieval windows</strong> may be offered at our discretion (no guarantee).
            </li>
          </ul>
        </Section>

        <Section id="liability" title="15. Disclaimers, Liability & Indemnification" badge="Legal">
          <ul>
            <li>
              <strong>Alpha — “AS IS”.</strong> No warranty of fitness, availability, or error-free operation. Objectives and
              roadmaps are not contractual commitments.
            </li>
            <li>
              <strong>Limitation.</strong> To the maximum extent permitted by law, our aggregate liability is limited to the
              greater of (i) €100 and (ii) the platform fees you paid in the 3 months preceding the event.
              <em>Consumer rights under mandatory law are not limited.</em>
            </li>
            <li>
              <strong>Indemnification.</strong> You will defend and hold us harmless from claims arising from your code, data,
              Functions, use, or infringement of third-party rights or law.
            </li>
          </ul>
          <p className="text-neutral-700">
            <strong>Consumer law non-waiver.</strong> If you are a consumer and mandatory laws in your country grant you
            additional rights, nothing here limits those rights.
          </p>
        </Section>

        <Section id="export" title="16. Export Controls & Sanctions" badge="Compliance">
          <ul>
            <li>
              You must comply with applicable <strong>export control</strong> and <strong>sanctions</strong> laws (e.g., EU, UK, U.S.). You warrant
              you are not located in, or a resident of, a sanctioned country or on a restricted list.
            </li>
            <li>
              You will not use Functory for prohibited end uses (e.g., weapons, WMD, or other restricted programs).
            </li>
          </ul>
        </Section>

        <Section id="law" title="17. Governing Law & Venue" badge="Jurisdiction">
          <ul>
            <li>
              Unless a different governing law is required by mandatory local law, these Terms are governed by the
              laws of <em>France</em> (excluding conflict-of-law rules). Venue: <em>Lille Métropole</em> courts.
            </li>
            <li>
              <strong>EEA/UK consumers:</strong> you may bring claims in your local courts and under your local mandatory law.
            </li>
            <li>
              <strong>Arbitration (where permitted):</strong> we may offer arbitration as a faster route; details provided
              on request. This clause does not apply where prohibited by law.
            </li>
          </ul>
        </Section>

        <Section id="misc" title="18. Miscellaneous" badge="Boilerplate">
          <ul>
            <li>
              <strong>Entire agreement.</strong> These Terms constitute the whole agreement and supersede prior agreements.
            </li>
            <li>
              <strong>Severability.</strong> If a clause is unenforceable, the rest remains in effect.
            </li>
            <li>
              <strong>Assignment.</strong> You may not assign these Terms without our written consent. We may assign in connection
              with a merger, acquisition, or asset sale.
            </li>
            <li>
              <strong>Force majeure.</strong> No liability for events beyond reasonable control.
            </li>
            <li>
              <strong>Notices.</strong> We may notify you by email, admin panel, or in-product message.
            </li>
            <li>
              <strong>No reverse engineering.</strong> You won’t attempt to access the platform’s source code or circumvent
              technical protections except where permitted by law.
            </li>
          </ul>
        </Section>

        <Section id="contact" title="19. Contact & Notices" badge="Support">
          <p>
            Legal inquiries, content notices (including DMCA-like takedowns), or questions about these Terms:
            <br />
            <strong>Email:</strong> <em>legal@functory.dev</em><br />
            <strong>Security:</strong> <em>security@functory.dev</em><br />
            <strong>Privacy/DPO:</strong> <em>privacy@functory.dev</em><br />
            <strong>Mailing address:</strong> <em>TODO: Legal entity & full address</em>
          </p>
          <p className="text-neutral-700">
            For copyright complaints, include: the Function URL, a precise description of the content, your contact
            details, and the legal basis for your request.
          </p>
        </Section>
      </div>
    </Page>
  );
}
