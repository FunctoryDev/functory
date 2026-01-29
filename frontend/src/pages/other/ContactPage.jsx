// src/pages/ContactPage.jsx
import React from "react";
import { Page } from "@/App";

const EMAIL = "contact@functory.dev";

function Badge({ children }) {
  return (
    <span className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide bg-neutral-100 text-neutral-700 ring-1 ring-neutral-200">
      {children}
    </span>
  );
}

function Section({ title, children, badge }) {
  return (
    <section className="rounded-2xl p-6 md:p-8 flex flex-col gap-4 bg-white border border-transparent shadow-sm hover:shadow-md transition-shadow">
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

export default function ContactPage() {
  return (
    <Page title="Contact" hideHeader>
      <div className="text-black space-y-10">
        {/* Hero */}
        <header className="space-y-3">
          <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">
            Contact — Functory
          </h1>
          <p className="max-w-3xl text-sm md:text-base text-neutral-600">
            To contact us, please send an email to the address below.
          </p>
        </header>

        <Section title="Get in touch" badge="Support">
          <p>
            Drop us a line at&nbsp;
            <a
              href={`mailto:${EMAIL}`}
              className="underline underline-offset-4 hover:text-black"
            >
              {EMAIL}
            </a>
            .
          </p>

          <div className="mt-4">
            <a
              href={`mailto:${EMAIL}`}
              className="inline-flex items-center justify-center rounded-xl px-4 py-2 text-sm font-medium bg-black text-white hover:opacity-90 active:opacity-80 transition"
            >
              Email Functory
            </a>
          </div>
        </Section>

        <p className="text-xs md:text-sm text-neutral-600">
          Thanks! We read every message.
        </p>
      </div>
    </Page>
  );
}
