// frontend/src/content/changelog.js

export const UPDATES = [
  {
  date: "2025-12-07",
  title: "Polishing Dynamic Pricing, Honest Catalog Signals & A Calmer Core",
  tags: ["Product", "UX", "Backend", "Refactor"],
  bullets: [
    "Wired the backend to safely accept dynamic pricing scripts from creators and persist them without opening obvious injection holes.",
    "Made function cards and detail pages actually surface dynamic pricing so users see what’s really happening, not just a static number.",
    "Turned the first version of “My Functions” into something usable: fixed the invisible list, wired the action buttons, and added a protected per-function stats view.",
    "Grounded the catalog categories in real tags (#ai, #finance, #utilities) and added a lightweight popularity ranking over the last 24 hours and 7 days.",
    "Started untangling an oversized core file into clearer modules so future me (and future contributors) don’t have to be scared of touching it."
  ],
  details: `## The problem
Dynamic pricing, creator dashboards, and catalog discovery were all *ideas* inside Functory — but too many of them were still stuck in my head or hidden in the backend.

A few concrete gaps:
- The backend could conceptually handle dynamic pricing, but there was no clean way to submit, store, and validate a pricing script from the product itself.
- The UI still behaved as if pricing was mostly static: function cards and detail pages didn’t explain or reflect how pricing was actually computed.
- The “My Functions” page existed but felt broken:
  - Content was technically there but visually invisible because of layout / styling issues.
  - Action buttons didn’t reliably take you to the function page, its settings, or any stats view.
- The catalog categories looked like filters, but they weren’t really wired to meaningful semantics.
  - “AI”, “Finance”, “Utilities” were more labels than actual logic.
  - There was no sense of “what’s hot” — no ranking for the last 24 hours or 7 days.
- And underneath all of this, a giant core file was slowly becoming a liability: too big, too coupled, too intimidating to change.

If Functory wants to be a place where creators *trust* the platform and users can actually discover good functions, these basics can’t stay fuzzy.

## What shipped

1. **A safer path for dynamic pricing scripts**
   - Added a backend endpoint that accepts a function’s dynamic pricing script and related config, then persists it in a controlled way.
   - Put guardrails around inputs:
     - Strict schema validation on the payload.
     - Clear separation between what gets stored as code and what is treated as data.
     - Basic sanity checks to prevent obviously dangerous constructs before a script ever runs.
   - The goal isn’t to solve all security questions in one day, but to move from “no path” to “structured, reviewable path”.

2. **UI that actually shows dynamic pricing**
   - Updated function cards so they can show:
     - Fixed prices when a function uses static pricing.
     - A visual hint and label when a function is priced dynamically.
   - Updated the function detail page to:
     - Explain whether pricing is fixed or dynamic.
     - Surface the effective price users will pay, while still being honest that some logic runs behind the scenes.
   - Small touches, but together they reduce the gap between “what the platform does” and “what the user understands”.

3. **“My Functions” as a real management surface**
   - Fixed the rendering issue where the list content was present but effectively invisible due to styling/opacity problems.
   - Cleaned up the layout so the page feels like an actual cockpit rather than a glitchy prototype.
   - Wired the action buttons so they now:
     - Link reliably to the function’s public/detail page.
     - Link to the existing function settings/edit page.
     - Link to a new per-function stats view.
   - Added a **protected route** for per-function stats:
     - Only the creator (or an authorized owner) can access it.
     - The backend checks both authentication and ownership before returning stats.
   - It’s still early, but creators now have a tangible “home” to manage each function.

4. **Catalog categories with real meaning and lightweight popularity ranking**
   - Made catalog categories depend on function tags:
     - “AI Models” → functions tagged with \`#ai\`.
     - “Finance” → functions tagged with \`#finance\`.
     - “Utilities” → functions tagged with \`#utilities\`.
   - Implemented a popularity ranking using run metrics over:
     - The last **24 hours**.
     - The last **7 days**.
   - Defined a simple scoring formula based on recent run counts (and room to refine later).
   - To avoid hammering the database:
     - Added a place to store aggregated scores instead of recalculating everything on every request.
     - Introduced a small background-style update strategy (or at least cached computation), with careful attention to how and when scores are refreshed.
   - When schema changes were needed, they were shipped via:
     - An idempotent Alembic revision on \`alembic.dev.ini\`.
     - Validation in dev.
     - Then promotion to \`alembic.prod.ini\` once it behaved correctly.

5. **A calmer, more modular core**
   - Started breaking down an oversized core file into smaller, focused modules.
   - Pulled apart responsibilities so that:
     - Pricing, billing, and popularity logic live in their own areas.
     - “Core” becomes more of a stable backbone than a dumping ground.
   - The refactor is deliberately incremental:
     - No big bang rewrite.
     - Just making it easier for future changes to be safe, testable, and understandable.

## Why it matters
None of today’s changes are flashy on their own, but together they quietly make Functory more honest and more sustainable.

- Creators now have a clear, safer way to attach dynamic pricing logic to their functions.
- Users see pricing that aligns with reality instead of a static label that may or may not reflect what happens on run.
- The “My Functions” page begins to look and feel like a real control panel instead of a broken prototype.
- The catalog gains a first sense of **structure** (tags) and **pulse** (recent popularity), which will be essential as more functions arrive.
- The core of the codebase becomes a little less scary, which is important if Functory is going to grow beyond a single person’s head.

Small steps, but each one reduces friction and confusion for future users — and for future me.

## How we built it
- Defined a clear backend contract for dynamic pricing scripts and stored them with validation and basic safety checks.
- Reused existing billing primitives so dynamic and fixed pricing share the same microtoken pipeline instead of inventing a separate path.
- Updated the cards and detail pages to show pricing mode and effective price in a way that doesn’t overwhelm non-technical users.
- Debugged and fixed the visual issues on “My Functions”, then methodically wired navigation:
  - From list → function page.
  - From list → settings/edit page.
  - From list → creator-only stats.
- Implemented tag-based category filters in the catalog and added a score computed from recent runs, with aggregation to avoid per-request recalculation.
- Introduced or updated an Alembic revision (dev first, then prod) for any new tables/columns needed for popularity or stats.
- Started splitting the core file along logical seams so that future changes can land in the right place instead of adding to the giant blob.

## What’s next
- Tighten validation and sandboxing for dynamic pricing scripts, including clearer error messages when something is rejected.
- Expand the per-function stats page so creators can see not just counts, but trends and revenue in a way that stays simple.
- Iterate on the popularity score (weighing recency, failures, and maybe creator-set signals) once there’s more data.
- Continue the core refactor gradually, aiming for modules that are small enough to be comfortable for contributors who weren’t there on day one.
- Keep polishing “My Functions” so it becomes the default place creators open when they land on Functory.

Still early, still imperfect — but each of these changes makes Functory a bit more honest, a bit more usable, and a bit easier to grow without breaking everything.`
},
  {
  date: "2025-12-06",
  title: "Functions That Price Themselves, Safe Stops & First Liquidity Pockets",
  tags: ["Billing", "Product", "UX", "Reliability"],
  bullets: [
    "Let functions define their own pricing logic, unlocking fully dynamic pricing that can react to inputs, tiers, or any rule the creator encodes.",
    "Redesigned the API key creation flow with a clearer, calmer UI so it’s easier to generate and understand keys without breaking focus.",
    "Added the ability to interrupt a running execution from both the editor and the executor, so users can safely stop runaway or misconfigured runs.",
    "Started wiring liquidity pockets so dynamically mispriced functions can still refund end users, making Functory feel safer and more forgiving over time.",
    "Began building “My Functions” management pages so creators can see and control their portfolio in one place, even if the first version is still a bit buggy."
  ],
  details: `## The problem
As Functory gets more powerful, the risk grows that it also gets more **fragile** for real users.

Pricing was still mostly static and guessy:
- A function had a price, but it couldn’t adapt to inputs, tiers, or usage patterns.
- There was no safety net if a “clever” dynamic function suddenly became too expensive for the end user.

On the experience side:
- API keys were created via a form that worked, but didn’t feel trustworthy or clear.
- Long-running runs could get stuck or misconfigured with no easy way to stop them.
- Creators had no central place to see and manage “their” functions once they started publishing.

If Functory is going to host serious workloads and many creators, it needs three things:
1. Pricing that can evolve with the function.
2. Safety mechanisms when something goes wrong.
3. A basic cockpit for the people actually shipping functions.

## What shipped

1. **Dynamic pricing as a first-class citizen**
   - Functions can now expose a **pricing function** that returns a price instead of relying only on fixed numbers.
   - This opens the door to pricing that depends on inputs, dataset size, tiers, or any logic the creator encodes.
   - Under the hood, Functory still works in microtokens; the pricing function just tells the platform *how* to compute the right amount.

2. **A clearer API key creation flow**
   - Reworked the API key creation page with a cleaner layout and more legible hierarchy.
   - The new UI makes it easier to:
     - Create a key without feeling like you might break something.
     - Understand what the key is for and how to use it.
   - The goal: generating a key should feel as safe and obvious as copying a password manager entry.

3. **Interrupting runs from the editor and executor**
   - Added a **“stop” / interrupt** capability for runs:
     - From the editor, when you’re experimenting.
     - From the executor, when something goes wrong in a live execution.
   - This gives users a safety valve against runaway loops, wrong parameters, or accidental heavy workloads.

4. **First steps toward liquidity pockets**
   - Started wiring the concept of **liquidity pockets**:
     - A function can accumulate a small reserve over time from its runs.
     - When a dynamic price ends up being “wrong” in a way that hurts the end user, the pocket can be used to refund them.
   - The goal is to make Functory feel **low-friction and safe** even when pricing logic is experimental or evolving.

5. **Early “My Functions” management pages**
   - Began building the **“My Functions”** area where creators can see and manage all their published functions.
   - The current version is still buggy and incomplete (listing / display issues), but the skeleton is in place:
     - A central view for your functions.
     - A natural future home for per-function stats, pricing, and management actions.

## Why it matters
Dynamic pricing, stop buttons, and liquidity pockets all point in the same direction:

> “Functory should feel powerful **and** forgiving.”

- Dynamic pricing lets creators encode real-world logic instead of freezing a number forever.
- Interrupting runs protects both users and infrastructure from accidents and experiments gone wrong.
- Liquidity pockets give the system a way to **be generous** when pricing misfires, instead of leaving users to eat the cost.
- “My Functions” is the beginning of treating creators as long-term operators, not just one-off uploaders.

Together, these changes push Functory closer to being a place where you can:
- Ship serious functions.
- Experiment with pricing.
- Still feel safe if something isn’t perfect yet.

## How we built it

For dynamic pricing:
- Defined a contract for an optional **pricing function** that Functory can call to obtain a price in microtokens.
- Ensured that execution of the pricing logic is isolated and validated, so bad prices can be detected before they hurt users.
- Hooked this into the existing billing pipeline so dynamic and fixed pricing share the same underlying microtoken logic.

For the API key UI:
- Simplified the layout around one primary action: **create a key and understand it**.
- Clarified labels, hints, and spacing to reduce cognitive load and make copy/paste flows smoother.
- Kept room for future options (scopes, limits) without overloading the current version.

For run interruption:
- Introduced a “cancel / stop” signal that can be sent from both the editor and the executor UI.
- Propagated this signal through the backend so underlying workers can actually terminate the run instead of just hiding the UI.
- Handled edge cases where runs finish around the same time as the stop request.

For liquidity pockets:
- Sketched the data model needed to track per-function reserves.
- Started the wiring between run billing, creator revenue, and the future refund logic.
- Focused on making sure this can evolve without breaking the core microtoken billing model.

For “My Functions”:
- Built the first iteration of a creator-facing listing of functions.
- Wired basic queries and display components, even if the UI still has bugs and missing states.
- Treated this as the foundation for a real creator dashboard rather than a one-off screen.

## What’s next
- Harden the dynamic pricing path: better validation, clearer error messages, and safer defaults when pricing functions misbehave.
- Flesh out liquidity pockets so real refunds can happen automatically in well-defined scenarios.
- Iterate on the API key UI with real usage feedback: better affordances, maybe scopes and limits.
- Fix the bugs and polish the **“My Functions”** pages so creators have a reliable home for managing their work.
- Keep improving run interruption so it feels instant and trustworthy, even under heavy load.

Step by step, Functory is becoming not just a place to run code, but a place where **pricing, safety, and creator experience** all pull in the same direction.`
},
  {
  date: "2025-12-05",
  title: "Seeing the Traffic & Teaching Functory to Price Itself",
  tags: ["Analytics", "Billing", "Infrastructure", "Product"],
  bullets: [
    "Integrated Google Analytics 4 so Functory can finally see where visitors come from and how they move through the product.",
    "Refactored core backend pieces to simplify internals and make room for more reliable pricing and billing logic.",
    "Started wiring an automatic pricing system that can propose sane defaults from a function instead of forcing creators to guess numbers."
  ],
  details: `## The problem
Functory was flying half-blind.

The product was evolving fast, but there was no clear view of **where traffic came from**, which pages actually converted, or which features people touched before bouncing.  
At the same time, the backend had accumulated just enough complexity to make every new billing-related change feel a bit risky.

On top of that, pricing still relied heavily on manual guesses:
- Creators had to pick a number without much guidance.
- The platform had microtokens and tiers, but no real "brain" to suggest good defaults.

If Functory wants to be the place where people just upload a function and get on with their lives, it needs two things:
- Clear visibility on what users do.
- A pricing layer that **helps**, instead of getting in the way.

## What shipped
Three foundations to make the next steps easier and smarter:

1. **GA4 integration for real product analytics**
   - Added Google Analytics 4 to the frontend so Functory can finally see **where visitors come from** and how they move through key paths.
   - Started tracking core events (landing, signup, catalog exploration, function pages) to understand which flows actually work.
   - Laid the groundwork for later funnels, cohorts, and experiments without turning the UI into an analytics dashboard.

2. **A cleaner backend surface**
   - Refactored internal modules around billing and core services to be easier to reason about.
   - Reduced some of the “historical” coupling that made pricing changes scarier than they needed to be.
   - The goal isn’t to rewrite everything — just to make the most critical pieces **boring, predictable, and testable**.

3. **First steps toward automatic pricing**
   - Started wiring a pricing layer that can infer sensible defaults from a function, instead of asking creators to invent numbers from scratch.
   - The idea: combine hardware tier, expected run time, and platform constraints to propose a fair starting point in microtokens.
   - This is the beginning of a system that can evolve into **adaptive, data-informed pricing** over time.

Individually, these don’t change what a visitor sees.  
Together, they set the stage for a product that learns and improves instead of guessing.

## Why it matters
Analytics, refactors, and “internal pricing systems” all sound like back-office work.  
But they directly affect how Functory feels:

- With GA4, growth is no longer a mystery — you can see which channels and pages actually matter, and focus energy there.
- With a cleaner backend, each new feature doesn’t have to fight the ghosts of old decisions.
- With automatic pricing, creators move closer to the dream experience: **upload function → get a sane price → tweak if needed → ship**.

The long-term goal is simple:
> “Functory should understand enough about your function to help you price it fairly, not leave you guessing in the dark.”

Today is just the first step.

## How we built it
- Integrated the GA4 snippet into the frontend and wired it to key navigation and product events.
- Chose a minimal initial set of events to avoid noise while still answering the basics: *where do people arrive, what do they touch, and where do they drop?*
- Verified that events flow correctly into GA4 so future dashboards and funnels can be built on top.

On the backend:
- Extracted and cleaned up parts of the billing and core logic to make responsibilities clearer.
- Paid down some technical debt that would have made automatic pricing brittle if left untouched.
- Sketched a dedicated pricing layer that will own the logic for **suggested prices** and later, smarter adjustments.

For automatic pricing:
- Defined the first version of what a “pricing suggestion” should consider (compute tier, microtoken model, platform safety margins).
- Started connecting that logic to the publishing flow so creators can see a suggested price instead of an empty field.

## What’s next
- Refine the GA4 event model and build simple dashboards: where signups come from, how far people go into the product, and where they get stuck.
- Evolve the automatic pricing system from “reasonable default” to “data-informed suggestions” as more runs and costs accumulate.
- Keep tightening the backend around billing and pricing so Functory can support more tiers, more traffic, and more creators without losing reliability.

Still early, still small — but these kinds of foundations are what make it possible to grow without guessing, and to price compute in a way that feels **fair for both users and creators**.`
},
  {
  date: "2025-12-01",
  title: "Microtokens, Cheap Compute & A Quieter, Faster Functory",
  tags: ["Billing", "Performance", "Product", "Infrastructure"],
  bullets: [
    "Introduced **microtokens** so Functory can bill ultra-cheap compute tiers with sub-second precision, without losing track of value.",
    "Fixed a performance bug in the new UI by simplifying an over-animated footer that was quietly slowing everything down."
  ],
  details: `## The problem
Functory’s pricing model was starting to hit a wall.

As cheaper compute tiers came online, the old “whole token” billing made everything feel either too coarse or too hacky.  
Charging 0.005 tokens per second is fine on paper, but in reality it meant rounding, confusion, and a feeling that the meter didn’t quite match what the machine was doing.

At the same time, the new design was beautiful but not entirely honest: the footer carried heavy, continuous animations that looked nice in short demos but made the experience feel sluggish over longer sessions — especially on less powerful machines.

The product wanted to feel **sharp and lightweight**. The foundations weren’t fully there yet.

## What shipped
Two small but meaningful shifts:

1. **Microtokens for precise, cheap compute**
   - Added support for **microtokens** so billing no longer has to pretend everything costs a whole token.
   - Functory can now bill **very low-cost tiers** with sub-second precision while still keeping a clean internal accounting model.
   - This unlocks a future where “small, fast functions” on modest hardware feel natural — and still properly tracked.

2. **A lighter, calmer interface**
   - Tracked down a performance issue to a **heavily animated footer** that was always running, even when it wasn’t adding much value.
   - Simplified the animations and reduced the workload on the browser, especially on long pages.
   - The result: less noise, less hidden cost for the user’s CPU, and a UI that feels more respectful of attention and hardware.

None of this radically changes the screenshots. But it changes how the product *feels*.

## Why it matters
Microtokens are not a marketing feature. They’re a quiet statement:

> “We’re taking precision seriously, even when the numbers are small.”

If Functory wants to host a world of small, composable utilities — scripts, tools, agents — it needs a billing layer that doesn’t flinch when something costs fractions of a cent.  
Microtokens make it possible to ship **cheap, honest compute** without hand-waving.

The UI work follows the same spirit.

Nice animations are easy. A fast, quiet UI that stays fast after 100 runs, 50 tabs, or an old laptop… that’s harder.  
Fixing the footer is a small step toward a product that chooses **clarity and speed** over visual ego.

## How we built it
- Extended the billing logic to support **micro-level units** while keeping the mental model of “tokens” for humans.
- Ensured existing data can be interpreted consistently, so old runs and new runs still make sense side by side.
- Verified that pricing for new cheap tiers flows correctly from model config → compute tiers → tokens → microtokens → invoices.

On the performance side:
- Profiled the new layout until the culprit became obvious: a footer that was always doing work in the background.
- Reduced animation complexity and frequency, keeping a bit of personality but cutting unnecessary strain.
- Re-tested on multiple browsers and machines to make sure the change actually makes the page feel lighter, not just look different in dev tools.

## What’s next
- Keep tightening the billing model as more compute tiers appear, always pushing for **fairness and transparency** rather than cleverness.
- Add better internal tools to inspect run costs at microtoken level, so it’s easy to see where time and money go.
- Continue hunting down small performance leaks in the UI: anything that wastes the user’s CPU or attention is worth revisiting.

Still a tiny product, still early — but these quiet updates are the kind that let Functory scale without drifting away from its promise:  
**simple, honest infrastructure for people who just want their code to run, and to be paid fairly when it does.**`
},
  {
  date: "2025-11-30",
  title: "A Clearer Homepage & SEO Foundations That Actually Work",
  tags: ["Product", "Design", "SEO", "Growth"],
  bullets: [
    "Redesigned the Functory homepage with a cleaner, more focused UI that explains the mission in plain language and makes it easier to understand why you’d want to sign up.",
    "Got the full sitemap.xml + sub-sitemap pipeline working end-to-end in production, so Functory is finally speaking clearly to both users and search engines."
  ],
  details: `## The problem
Functory was starting to do a lot, but the homepage still felt like a *work in progress*.

It didn’t explain the core promise in a simple sentence, it mixed too many ideas above the fold, and it didn’t really guide newcomers to “ok, what do I do next?”.  
At the same time, the sitemap work was technically in place but not fully wired: crawlers weren’t consistently getting the right XML entry point in production.

The product was getting better every day, but the **first impression** (for both humans and robots) wasn’t keeping up.

## What shipped
Two concrete pieces that bring the story and the infrastructure closer together:

1. **A redesigned homepage**
   - A cleaner hero that focuses on *one clear message*: ship Python functions instantly and get paid when they’re used.
   - Shorter, sharper copy that explains what Functory is, who it’s for, and why it matters — without drowning people in details.
   - A layout that naturally pulls people toward **signing up** and discovering the catalog, instead of wandering around and bouncing.

2. **A sitemap that actually speaks for the product**
   - Fixed the sitemap.xml routing so the **root sitemap** and all sub-sitemaps are correctly served in production.
   - Ensured that search engines now see the **real, structured picture** of Functory’s content: ideas, functions, articles, and more.
   - Turned the sitemap from a theoretical feature into a **reliable SEO foundation** that should boost long-term visibility.

Individually these changes are small, but together they make Functory easier to discover and easier to understand.

## Why it matters
A platform can have strong tech and still lose people in the first 5 seconds.

The new homepage is an honest attempt to:
- Respect visitors’ time with **simple, direct messaging**.
- Make the signup step feel natural, not pushy.
- Show that there’s a real product behind the words, not just a vague idea.

On the SEO side, having a correct, live sitemap.xml (and working sub-sitemaps) is one of those quiet wins:
- Search engines can crawl more efficiently.
- Long-tail content has a better chance to be indexed.
- Future GEO work (long-tail articles, structured ideas) now rests on a **solid indexing backbone**.

It’s not a viral growth hack, but it’s the kind of groundwork that compounds over months.

## How we built it
- Reworked the homepage sections around a simple narrative:  
  **What Functory is → Why it’s useful → How to start.**
- Trimmed and rewrote copy to stay concrete: less buzzwords, more “here’s what you can actually do”.
- Kept the visual style consistent with the rest of Functory, but gave it more breathing room: better spacing, clearer hierarchy, and a signup path that feels intentional.

On the infrastructure side:
- Hooked the sitemap generation and serving correctly into the backend and deployment flow.
- Verified that \`/sitemap.xml\` now exposes the **dynamic sitemap index**, and that sub-sitemaps are reachable and valid.
- Treated this as a deployment concern, not a one-off script, so it stays reliable as the product evolves.

## What’s next
- Watch how the new homepage performs: signups, bounce rate, and how far people explore after landing.
- Keep tightening the copy and layout as feedback comes in — this is a first good iteration, not the final version.
- Build on the fixed sitemap with more **SEO and GEO experiments**: topic clusters, better internal linking, and long-tail pages that directly point to runnable functions.

Still early, still a tiny team, but each of these small, quiet improvements makes Functory a bit easier to find — and a bit easier to believe in.`
},

  {
  date: "2025-11-29",
  title: "Dynamic Sitemaps & Machine-Readable Discoverability Layer",
  tags: ["SEO", "GEO", "Indexing", "Infrastructure"],
  bullets: [
    "Shipped a **dynamic sitemap.xml system** with structured sub-sitemaps so Google can fully understand and crawl Functory’s content at scale.",
    "Designed the sitemap layer as a **machine-readable map** for both search engines and future LLMs, significantly boosting Functory’s long-term online visibility.",
  ],
  details: `## The problem
Functory was becoming rich in content — functions, ideas, articles, profiles, changelog entries — but search engines still didn't have a **clear, canonical map** of everything that mattered.

Without a well-structured sitemap, Google has to guess which pages are important, how they relate to each other, and when they were last updated.  
For future LLMs, the situation is similar: they benefit from clean, discoverable URL structures that highlight the most valuable knowledge on the site.

We needed a proper **indexing backbone**, not just pages floating around.

## What shipped
We rolled out a **complete sitemap system** built for both scale and clarity:

- A central **\`sitemap.xml\` hub** that acts as the single entry point for crawlers.
- Multiple **sub-sitemaps** (for example: ideas, functions, articles, changelog…) to keep things organized, explicit, and friendly for large-scale crawling.
- Dynamic generation so that **new and updated content** is automatically reflected without manual intervention.
- A structure that’s easy for search engines and future LLMs to parse, understand, and prioritize.

The result: Functory now exposes a **clean, hierarchical map** of its knowledge surface.

## Why it matters
A sitemap is not just an XML file — it’s a statement of intent about what matters on the site.

For Google and other search engines, this means:
- Faster discovery of new pages.
- Better understanding of how Functory’s content is organized.
- Higher chances that important long-tail pages actually get crawled and indexed.

For GEO (Generative Engine Optimization) and future LLMs, it means:
- A **structured, machine-readable index** of the concepts and use cases Functory cares about.
- More consistent exposure of articles, ideas, and examples that models can learn from.
- A stronger, more coherent presence when assistants answer questions about running or monetizing code in the cloud.

This update isn’t loud in the UI, but it’s a cornerstone for long-term visibility.

## How we built it
- Implemented a **server-side sitemap generator** that queries the core content models and emits:
  - A root \`sitemap.xml\` that lists all sub-sitemaps.
  - Individual sub-sitemaps focused on specific content families (e.g. articles, ideas, changelog updates).
- Ensured that each entry includes:
  - A stable canonical URL.
  - Accurate last-modified timestamps.
  - A structure that scales as Functory’s content grows.
- Kept the system **dynamic and composable**, so adding new content types or sections is straightforward.

The generator is wired into the deployment flow, so the sitemap always reflects the real, current shape of Functory.

## What’s next
From here, the plan is to:
- Refine **prioritization and update frequency** so that the most strategic pages are highlighted.
- Connect the sitemap logic more tightly with **SEO health checks** and SSR output to detect broken or missing links early.
- Experiment with GEO-aware patterns: internal linking, topic clusters, and structured content that make Functory a natural reference for developer workflows.

Today’s change is simple on the surface — an XML map — but it pushes Functory one step closer to being **impossible to ignore** for both search engines and the next generation of LLMs.`,
},
  {
  date: "2025-11-28",
  title: "Long-Tail Blogging Engine & Full SSR Indexability",
  tags: ["SEO", "Growth", "Content", "SSR"],
  bullets: [
    "Launched a full **blogging system** to publish long-tail articles that inspire new function ideas and establish Functory as a visible, legitimate platform for developers.",
    "Finalized **SSR coverage for all key pages**, making sure Google can correctly see, crawl, and index the real content behind every route.",
  ],
  details: `## The problem
Functory had a powerful core — run and monetize code in the cloud — but its **presence on the open web** was still too quiet.  
Without a real content engine, developers had fewer examples to spark ideas, and Functory remained harder to discover organically.

At the same time, even with an SSR foundation, not every page was fully ready for search engines. Some routes still behaved like an SPA first, SEO second — leaving visibility on the table.

## What shipped
We took two big steps toward long-term visibility and education:

1. **A complete blogging system**
   - Built a **long-form content engine** dedicated to function ideas, use cases, and deep dives.
   - Structured posts to help visitors imagine concrete things they can build: automation, data pipelines, AI tools, APIs, and more.
   - Designed the system as a strategic pillar for **Generative Engine Optimization (GEO)**: high-quality content that future LLMs can learn from when they talk about Functory and cloud code execution.

2. **Fully indexed SSR pages**
   - Completed the SSR pass on core surfaces so each page now exposes its **true content, titles, and descriptions** directly in the HTML.
   - Verified that detail pages, listings, and long-tail blog articles all render correctly for crawlers — not just for the browser.
   - Cleaned up edge cases where client-side rendering could still hide important information from search engines.

## Why it matters
A platform without a voice is invisible.  
The new blog gives Functory a **public narrative**: real examples, real code, and real ideas that help developers see what’s possible.

For growth, this means:
- More **entry points from search** (“how do I…”, “script to…”, “automate…”).
- More **trust** when people land on Functory and see depth, not just a landing page.
- More surface area for **future LLM training data**, so assistants can naturally recommend Functory when users ask how to run or monetize code.

On the technical side, finishing SSR for all key pages turns Functory into a **first-class citizen for search engines**: understandable, indexable, and worth ranking.

## How we built it
- Defined a **blog content model** aligned with how Functory actually works: ideas, categories, tags, and narratives that map directly to functions and use cases.
- Hooked the new blog into the existing SSR pipeline so each article is rendered once on the server, with consistent meta tags and semantic structure.
- Audited the SSR routes and made sure that every important page:
  - Renders critical content server-side.
  - Ships stable, deterministic HTML for crawlers.
  - Exposes canonical URLs and clean titles for long-tail topics.

## What’s next
From here, the plan is to:
- **Scale the editorial pipeline**, publishing a growing stream of useful, specific articles that help real developers solve real problems.
- Connect blog posts more tightly with **Functory functions** (e.g., “try this script now”), so content is not just informative but directly actionable.
- Keep refining SSR and GEO together: better internal linking, smarter sitemaps, and ongoing checks to ensure every new page is visible to both humans and machines.

This update quietly shifts Functory from “a product you have to be told about” to **a platform you can naturally discover, learn from, and trust** — one article at a time.`,
},
  {
  date: "2025-11-27",
  title: "Hotjar Insight Loop & UX Clarity Pass",
  tags: ["Analytics", "UX", "Product", "Growth"],
  bullets: [
    "Integrated **Hotjar user analytics** to observe real navigation patterns, spot friction, and understand where users get stuck.",
    "Opened a continuous **observe → learn → improve** loop so UX decisions are driven by real behavior instead of intuition alone.",
  ],
  details: `## The problem
We had strong instincts about how developers might explore Functory — but instincts are not data.  
Some pages performed well, others less so, and we could only guess where users were hesitating, dropping off, or getting confused.

Without a clear view of **real user journeys**, each UX improvement was a bit of a shot in the dark.

## What shipped
We integrated **Hotjar** across core Functory surfaces to see how people actually move through the product:
- **Heatmaps** to understand where users click, scroll, and stop paying attention.
- **Session recordings** to identify friction in navigation and where flows feel longer or more complex than they should.
- **Funnel and behavior analysis** to highlight bottlenecks in onboarding, function discovery, and execution paths.

All of this is wired into a simple review routine: watch real journeys, extract patterns, and translate them into concrete UX changes.

## Why it matters
Every unnecessary click is lost energy.  
Every confusing screen is a potential lost user.

By grounding decisions in real behavior, we can:
- Make the **first-time experience** smoother and more intuitive.
- Shorten the path from “I’m curious” to “I just ran my first function.”
- Respect developers’ time by removing subtle frustrations in navigation.

This update is not about flashy features — it’s about **listening more carefully** to what users are already telling us with their actions.

## How we built it
We instrumented Hotjar with scoped tracking to focus on:
- Key flows like signup, first run, function publishing, and changelog exploration.
- Critical UI elements that guide navigation (menus, CTAs, filters, search).

We also added **basic safeguards and anonymization** to keep tracking aligned with our values: understand behavior, not identities.  
From there, we set up a recurring “insight review” rhythm to turn observations into tickets and UX experiments.

## What’s next
Next steps:
- Prioritize the **highest-friction journeys** revealed by Hotjar and turn them into focused UX improvements.
- Run small, incremental tweaks and measure their impact over time.
- Use insights from Hotjar to shape **onboarding tours, empty states, and in-product guidance** so Functory feels more obvious, faster.

This is a quiet but important shift: instead of guessing what users need, we’re committed to **watching, learning, and iterating** — one session at a time.`,
},
  {
  date: "2025-11-22",
  title: "Safer Login Flow & Free Credits Onboarding Boost",
  tags: ["Auth", "UX", "Security", "Growth"],
  bullets: [
    "Added a **welcome popup** confirming the automatic $10 in free credits — helping new users try Functory instantly without friction.",
    "Removed the old **username requirement** during signup, making account creation noticeably faster and smoother.",
    "Upgraded the entire **login pipeline** for a safer, more reliable authentication flow.",
    "Temporarily disabled Facebook, Apple, and GitHub login to guarantee a **focused, high-quality, ultra-secure** login experience.",
  ],
  details: `## The problem
The signup experience was functional but introduced unnecessary friction: asking users for a username slowed down onboarding, and multiple social providers added complexity without improving reliability.  
At the same time, the credit onboarding flow wasn’t clearly communicated — many users didn’t realize they instantly receive **$10 to try the platform**.

## What shipped
We streamlined the entire authentication and onboarding pipeline:
- A new **credit confirmation popup** now appears right after signup, clearly showing users that they can run code immediately using their free credits.
- The signup form was simplified by **removing the username field**, reducing the time to create an account to just a few seconds.
- The login system was refactored for **stronger safety guarantees**, tightening the security surface and ensuring stable, predictable authentication.
- Facebook, Apple, and GitHub login options were **temporarily removed** to eliminate inconsistencies and secure the foundation of the auth system before reintroducing broader identity options.

## Why it matters
A fast and trustworthy signup process dramatically increases activation.  
By clarifying the free credits and making login safer, we reduce friction, improve trust, and let developers focus on the value: **running and monetizing code**.  

This update strengthens both **growth** (more users reaching the “first successful run”) and **security** (a tighter, cleaner auth surface).

## How we built it
We overhauled the auth configuration in Auth0, cleaned up unused connection providers, and improved the safety rules for token generation and session handling.  
The frontend signup flow was refactored to align with best practices: minimal fields, instant feedback, and integrated credit confirmation.  
Finally, we ensured that all login paths now follow a **single, unified, secure channel** for predictable behavior.

## What’s next
We plan to reintroduce additional login methods — but only after implementing **provider-specific hardening** and ensuring they meet our new security baseline.  
We’ll also experiment with **contextual onboarding** to help new users discover key features faster and convert more effectively.`,
},
  {
  date: "2025-11-12",
  title: "Full SEO-Ready SSR Debug & Keyword Rendering Fix",
  tags: ["SSR", "SEO", "Frontend", "Debugging"],
  bullets: [
    "Resolved a **critical SSR rendering issue** preventing React-based pages from exposing their dynamic keywords and meta tags to Google.",
    "Spent extensive time debugging the **hydration and metadata pipeline**, ensuring that all SEO fields from the SPA now render **server-side** for indexing.",
  ],
  details: `## The problem
Although Functory had an SSR setup, the actual **keywords and meta descriptions** generated in the SPA were still missing from the server-rendered HTML.  
This meant that Google could crawl the page but not fully understand its content — a major blocker for SEO visibility.

## What shipped
After several days of debugging across **vite-plugin-ssr**, **Express middleware**, and **React SEO context propagation**, we finally achieved full parity between SPA and SSR rendering.  
Now, every page — from function listings to user profiles — renders its title, description, and keywords **directly on the server** before hydration.  

This guarantees that crawlers see the same semantic structure as users, unlocking true indexation of Functory’s long-tail content.

## Why it matters
This fix massively improves **search visibility and credibility**.  
Functory’s unique keywords (e.g., “run Python in the cloud,” “monetize TypeScript functions”) can now be crawled and ranked effectively — a key step toward organic discovery and developer trust.

## How we built it
We reworked the SSR server to intercept rendered HTML, **strip existing SPA SEO tags**, and inject the correct metadata using a normalized and escaped pipeline.  
Edge cases like nested components, conditional meta updates, and async data were handled to ensure **deterministic SSR output**.  
A new health check verifies that SSR output matches expected meta values before deployment.

## What’s next
Next, we’ll automate **SEO regression checks** per page (snapshot testing of titles and meta tags) and link the pipeline to the **dynamic sitemap generator** for full SEO coverage.  
With this foundation, Functory’s content is finally both dynamic and discoverable — exactly as intended.`,
},
  {
  date: "2025-11-06",
  title: "SSR Integration & Staging Environment Setup",
  tags: ["SEO", "Infrastructure", "Deployment", "Quality"],
  bullets: [
    "Integrated a full **Server-Side Rendering (SSR)** system — allowing search engines to properly index **every page** of Functory, not just the homepage.",
    "Launched a **staging environment** to safely test new features and deployments before they reach production, ensuring **zero-downtime** and **high reliability**.",
  ],
  details: `## The problem
Before today, Google could only see Functory’s homepage — the rest of the site was rendered dynamically, invisible to crawlers.  
At the same time, every new deployment risked breaking production without a clean way to validate the build beforehand.

## What shipped
We implemented a **complete SSR pipeline**, transforming Functory into a dynamic yet crawlable web app.  
Now, search engines can index every function page, idea, profile, and changelog entry — massively expanding organic visibility.  

Alongside that, we created a **dedicated staging environment** that mirrors production. It lets us run full end-to-end checks before going live, preventing broken builds, SEO regressions, or routing issues.

## Why it matters
Visibility and reliability are two sides of the same coin.  
With SSR, Functory’s content can finally **rank, appear, and scale** across search engines.  
With staging, we can **move faster without breaking trust**, delivering continuous updates while keeping production stable.

## How we built it
The SSR layer uses **vite-plugin-ssr**, integrated directly with our React + FastAPI stack.  
During the Docker build, the frontend is pre-rendered and deployed alongside the backend.  
The staging setup runs as an isolated environment — complete with its own domain, reverse proxy, and health checks — so every change can be verified in real conditions before rollout.

## What’s next
Next step: linking SSR pages to automatic sitemap generation, and introducing **preview builds per branch** so contributors can validate their updates visually.  
This unlocks the next level of developer velocity and SEO precision for Functory.`,
},
    {
  date: "2025-11-05",
  title: "Persistent Front Reload & Deep Changelog Pages",
  tags: ["DX", "Frontend", "SEO", "Changelog"],
  bullets: [
    "Added an **automatic reload system** that refreshes the frontend when a new version of Functory is deployed — fixing issues caused by long-lived tabs (24h+).",
    "Introduced **detailed changelog pages** for each update, creating more content for both **curious users** and **search engines** while reinforcing transparency and discovery.",
  ],
  details: `## The problem
Some users kept Functory open for days, leading to subtle version mismatches between the frontend and backend — resulting in UI glitches or silent errors after new deployments.

## What shipped
We now detect when the app version changes in the background. If a newer build is available, the page prompts or auto-refreshes, ensuring everyone is always on the latest release. It feels smoother, safer, and less confusing.

Alongside that, the changelog got smarter: each update now has its **own dedicated detail page**, making it easier to explore context, motivations, and behind-the-scenes stories. This not only helps the community follow progress but also grows Functory’s SEO footprint organically.

## Why it matters
Developer experience isn't just about APIs — it's also about **trust, continuity, and communication**. Keeping sessions in sync avoids strange behavior, and detailed changelog entries create a transparent narrative around product evolution.

## How we built it
A lightweight version-check hook runs in the background and compares the deployed commit hash against the client’s. When a mismatch is found, it triggers a UI refresh or a notice.  
The changelog pages are statically generated at build time from the central \`UPDATES\` array, meaning **no extra backend logic** — just richer content.

## What’s next
Today, we kept pushing forward on integrating the scalable backend, a key milestone before the public live deployment. The core infrastructure is now taking shape: functions can run more efficiently across multiple backends, paving the way for a truly distributed compute system.

The next steps will focus on final refinements and stability checks before the live rollout. Each iteration brings Functory closer to a fully operational, production-ready launch. 🚀`,
},
  {
    date: "2025-11-03",
    title: "Full User Profile SEO Integration",
    tags: ["SEO", "Profiles", "Visibility"],
    bullets: [
      "Added complete **SEO support for all user profiles**, including **meta tags**, **structured data**, and **canonical URLs**.",
      "Each public profile now benefits from **automatic indexing** and **optimized snippets** for better visibility on search engines.",
    ],
    details: `## What shipped
We gave every public profile a real chance to rank: consistent meta tags, canonical URLs, Open Graph and Twitter cards, and JSON-LD structured data for profile entities.

## Why it matters
Search is the compounding engine for a marketplace. Profiles are now linkable, preview beautifully on social, and eligible for richer search snippets. This is the foundation for creator reputation and long-tail discovery.

## How we built it
We centralized SEO generation in a single utility and pipe it to the profile page at render time. Canonicals prevent duplicates between subdomains and filters. The structured data mirrors the visible content to keep trust with search engines.

## What’s next
Sitemaps for creators, profile badges that surface top functions, and a public collections layer to help curators boost the best builders.`,
  },
  {
    date: "2025-10-31",
    title: "Enhanced Function Editing & SEO Foundations",
    tags: ["UX", "Editor", "SEO"],
    bullets: [
      "Added a new **field renaming system** with **inline hints** — helping users understand how to use each function more easily.",
      "Introduced **Markdown support** in function descriptions, enabling **rich formatting** and cleaner presentation.",
      "Began **SEO system integration** to improve **search visibility and metadata consistency** across function pages.",
    ],
    details: `## What shipped
A smoother authoring experience: inline hints reduce friction, Markdown unlocks clear examples and usage notes, and the first bricks of function-level SEO are in place.

## Why it matters
Good DX turns casual experiments into published products. The faster creators can explain inputs and outcomes, the faster users can trust and run those functions.

## Behind the scenes
We refactored the editor schema so fields carry labels, hints, and display names without breaking runtime signatures. Markdown is sanitized at render to keep pages safe.

## What’s next
Automatic schema descriptions for parameters, richer preview for examples, and per-function structured data so great utilities can rank for the problems they solve.`,
  },
  {
    date: "2025-10-29",
    title: "Mobile Rework & UX Polish",
    tags: ["UX", "Mobile", "Bugfix", "UI"],
    bullets: [
      "**Major rework of the mobile version** — cleaner menu, properly adapted pages, and fixed crashes on mobile devices.",
      "Added **dynamic loading spinners** for a smoother and more responsive user experience.",
      "Increased **maximum description size** to allow for richer, more detailed function descriptions.",
      "Fixed **input reset issue** on public function pages — values now persist correctly when editing fields.",
      "Added **elegant icons** to navigation buttons for a more polished visual experience.",
    ],
    details: `## What shipped
Mobile finally feels first class. Navigation is simpler, forms don’t lose state, and long descriptions are supported. The new loading and icons make the app feel alive.

## Why it matters
Most discovery happens on phones. If publishing and running a function is delightful on mobile, creators can ship ideas from anywhere and users can try them instantly.

## How we approached it
We audited layout shifts and touch targets, then standardized component spacing. Inputs now preserve values during rerenders and route changes. Spinners communicate progress without blocking the UI.

## What’s next
Per-page mobile density presets, offline friendly drafts for on-the-go editing, and gesture shortcuts for quick run and share.`,
  },
  {
    date: "2025-10-27",
    title: "IPv6 & Scalable Executor Network",
    tags: ["Infra", "Networking", "DevOps"],
    bullets: [
      "Added full **IPv6 support** on functory.dev and functory.fr — a key step to ensure file access from remote executors.",
      "This is one of the **visible parts of a major ongoing infrastructure upgrade** aimed at making Functory’s executor system fully scalable and resilient under heavy load.",
    ],
    details: `## What shipped
Dual-stack networking so remote executors can reliably reach storage and APIs over modern networks. This unblocks more regions and providers.

## Why it matters
Execution reliability is non-negotiable. IPv6 ensures stable connectivity as clouds roll out v6-first networks and enterprise firewalls evolve.

## Behind the scenes
We hardened DNS, TLS, and presigned link paths for both stacks and validated egress rules from remote compute backends. Observability was upgraded to trace cross-network hops.

## What’s next
Horizontal auto-scaling for executors, smarter placement by data locality, and policy-based throttling to protect shared resources during spikes.`,
  },
  {
    date: "2025-10-26",
    title: "Seamless Updates & Profile Improvements",
    tags: ["DevOps", "UX", "Bugfix"],
    bullets: [
      "Deployed a new **smart Blue-Green update system** — updates now roll out instantly with **zero downtime**.",
      "Minor **rework of the user profile page** for better clarity and smoother experience.",
      "Fixed a **bug preventing users from editing their reviews** on function pages.",
    ],
    details: `## What shipped
Blue-Green deploys across the stack with automatic health checks and instant traffic cutover. Profiles received clarity tweaks and review editing is back.

## Why it matters
Speed and trust. We can ship more often without interrupting runs, and creators regain control over their public feedback.

## How we built it
Release artifacts are versioned, probed in parallel, and flipped via atomic router changes. Rollback is a single switch if health signals regress.

## What’s next
Progressive rollouts per region, canaries for high-risk changes, and deploy dashboards exposed publicly for build in public transparency.`,
  },
  {
    date: "2025-10-25",
    title: "Function Ideas System",
    tags: ["Community", "Product", "UX"],
    bullets: [
      "Added a new **Function Ideas system** — users can now post ideas for functions they’d like to see built.",
      "Other users can **upvote ideas** to bring them higher in the feed and show community interest.",
      "Each idea supports **statuses** (`unsolved`, `solved`) and allows **linking real functions** created in response.",
      "The original poster can **validate** a function as the official solution, or **reject** others if not suitable.",
      "Added **comments and discussions** under each idea, creating a dynamic **community feed** of ideas and feedback.",
    ],
    details: `## What shipped
A lightweight marketplace of problems. People can post needs, rally interest, and close the loop by linking the function that solves it.

## Why it matters
Marketplaces grow when demand speaks clearly. Ideas with proof of interest help creators prioritize and ship solutions that get used.

## Design notes
We made status explicit, linked artifacts both ways, and kept comments focused on unblockers and acceptance criteria. Moderation tools are minimal but extensible.

## What’s next
Bounties, requesters pledging tokens, and analytics for creators to spot high-intent niches.`,
  },
  {
    date: "2025-10-23",
    title: "How to Create a Function on Functory",
    tags: ["Docs", "Education", "AI", "UX"],
    bullets: [
      "Added a full **tutorial page** explaining step-by-step how to write and publish a Python function on Functory.",
      "Introduced a **ready-to-use LLM prompt** optimized for ChatGPT, Claude, and Gemini to help users auto-generate new functions for Functory.",
    ],
    details: `## What shipped
A zero-to-publish guide and a production-ready prompt that helps new builders scaffold real functions fast.

## Why it matters
Time to first shipped function is the north-star for creator activation. Clear steps and good defaults remove friction and build confidence.

## How it works
The tutorial maps creation, packaging, inputs, outputs, and publishing. The prompt nudges best practices like clear parameter names, deterministic outputs, and file handling.

## What’s next
Starter templates by category, checklists in the editor, and one-click examples that users can remix.`,
  },
  {
    date: "2025-10-22",
    title: "Debug: Function Input Display",
    tags: ["Bugfix", "Frontend", "UX"],
    bullets: [
      "Fixed a display issue where input fields were not appearing on individual function pages even when signatures were present.",
    ],
    details: "",
  },
  {
    date: "2025-10-21",
    title: "Verified Accounts",
    tags: ["Trust", "UX"],
    bullets: ["Implemented account verification to reassure function publishers."],
    details: "",
  },
  {
    date: "2025-10-19",
    title: "Sharing made easy",
    tags: ["Social", "Growth", "UX", "Reliability"],
    bullets: [
      "**New sharing options for functions** — every public function page now includes quick-access buttons to share on major platforms plus a built-in **QR code generator** for instant mobile sharing or embedding.",
      "**[FIX] Live link reliability** — functions published under `/f/` now generate fully working URLs instantly after publishing, fixing the previous mismatch between preview and live links.",
    ],
    details: `## What shipped
One-tap sharing and QR codes on every public function. We also fixed a link generation edge case so shared URLs work immediately after publish.

## Why it matters
Distribution is part of the product. Creators can now promote functions anywhere and users can try them with a scan.

## Implementation
We standardized social meta, added a compact share bar, and generate QR codes on the fly. Link validity is checked post-publish with a fast health probe.

## What’s next
UTM presets for creators, short links for print, and embeddable run buttons for blogs and docs.`,
  },
  {
    date: "2025-10-18",
    title: "User Settings & Owner Pricing",
    tags: ["Personalization", "Economy", "UX"],
    bullets: [
      "**New user settings page** — a fully modular preferences panel is now available, letting everyone personalize their Functory experience (UI, runs, pricing behavior, etc.).",
      "**New date & currency personalization** — users can now choose their preferred date/time format and display currency, with automatic conversion and multi-source rate fallback for reliability.",
      "**Owner runs now cost at base rate (0.001 $/s)** — creators executing their own public functions are now charged at cost only, paving the way for built-in demo examples and sandboxed showcases.",
      "**UI polish & visual refresh** — several core components and buttons were reworked for consistency and impact, alongside a redesigned homepage hero for a cleaner, more engaging first impression."
    ],
    functions: [
      {
        name: "New settings",
        changes: [
          "Added **Date format** — lets users pick between `YYYY-MM-DD`, `DD/MM/YYYY`, or `MM/DD/YYYY`.",
          "Added **Time display** — toggle between 24-hour and 12-hour clock formats.",
          "Added **Display currency** — choose how prices are shown (`Tokens`, `USD`, `EUR`, `JPY`, `GBP`, `CNY`, `AUD`, `CAD`, `CHF`, `HKD`, `SGD`, `KRW`, `INR`).",
          "Added **Timezone preference** — customize how timestamps and run history are displayed based on your local time zone.",
          "Settings system is now modular and updates instantly without requiring a page reload.",
        ],
      },
    ],
    details: `## What shipped
A modular settings center that personalizes how numbers, dates, currencies, and runs appear. We also introduced cost pricing for owners to encourage demos and iteration.

## Why it matters
Personalization increases clarity and trust. Owner-at-cost unlocks safer public demos and encourages creators to improve their own products without tax.

## Under the hood
Settings are stored per user with instant application across the UI. Currency conversion falls back to multiple sources to stay resilient.

## What’s next
Per-function pricing previews in the editor, gentle onboarding to recommended defaults, and later, team-level policies.`,
  },
  {
    date: "2025-10-17",
    title: "Reviews, Versioning & In-App Feedback",
    tags: ["Community", "Editor", "Reliability", "UX"],
    bullets: [
      "**Full review system is live** — anyone can now rate and comment on public functions, letting the community share real feedback and discover quality code.",
      "**New in-app feedback widget** — share ideas, report bugs, or send suggestions directly inside Functory to help shape its future.",
      "**Runs that fail are now automatically labeled as errors** in the backend, improving clarity and debugging visibility.",
      "**Run history is now integrated inside the editor**, showing all your past executions with full details and logs in one place.",
      "**[DEBUG]:** Each republish now creates a unique version, ensuring every release is properly tracked instead of silently overwriting older ones.",
    ],
    details: `## What shipped
Public reviews to create a quality signal, an in-app channel to talk to us, clear error labeling for failed runs, embedded run history in the editor, and strict versioning on republish.

## Why it matters
Trust compounds when good work is discoverable and feedback loops are fast. Versioning keeps releases auditable and reversible.

## Notes on design
We optimized for signal over noise with simple ratings and structured comments. Version IDs are immutable and linked to run history.

## What’s next
Reply notifications, flagged review workflows, and author replies that can be marked as helpful by the community.`,
  },
  {
    date: "2025-10-16",
    title: "Public run history is live",
    tags: ["Transparency", "Debugging", "Insight"],
    bullets: [
      "Public function pages now feature a **run history panel**, showing recent executions, statuses, and outcomes.",
      "It’s a big step for transparency and benchmarking — users can now see what’s happening under the hood in real time",
    ],
    details: `## What shipped
A public timeline of recent executions per function with status and outcome summaries.

## Why it matters
Visibility drives confidence. Prospective users can gauge stability and performance before they integrate a function.

## Implementation
We paginate recent runs, redact sensitive inputs, and cache summaries for fast page loads.

## What’s next
Trend charts for success rates and latency bands, plus filters by run type.`,
  },
  {
    date: "2025-10-15",
    title: "Unlisted functions, linked bundles & faster run loading",
    tags: ["Editor", "Backend", "Performance", "Visibility"],
    bullets: [
      "Editor now supports **project IDs in URLs**, allowing seamless deep-linking and context preservation while editing.",
      "Backend updated to **associate submitted bundles with their originating project ID**, ensuring proper linkage and traceability.",
      "Runs page optimized — **requests are now batched** and the detailed result sheet is **lazy-loaded** only when opened, improving performance and reducing initial load time.",
      "Added the ability to **mark a function as unlisted**, keeping it hidden from the public catalog and search while still accessible via direct link.",
    ],
    details: `## What shipped
Deep links with project IDs, stronger provenance between bundles and projects, faster run history via batching and lazy loading, and unlisted visibility for private sharing.

## Why it matters
Creators need reliable references between source and artifacts. Unlisted links enable private reviews without polluting discovery.

## Under the hood
IDs are carried through submit paths and verified at read time. We reduced initial payloads and moved details behind on-demand loaders.

## What’s next
Team previews, expiring share links, and protected unlisted runs gated by roles.`,
  },
  {
    date: "2025-10-13",
    title: "Personal run history with full logs & results",
    tags: ["Dashboard", "Insight", "Improvement"],
    bullets: [
      "A brand new **Runs page** is live — every user can now browse their full execution history in one place.",
      "Each run displays the executed function, the detailed logs, and the final result — all neatly organized and saved for later inspection.",
      "This makes debugging, tracking, and learning from past executions effortless — Functory now keeps your entire compute journey at your fingertips.",
    ],
    details: `## What shipped
A home for your compute: all runs, logs, and outputs in one searchable place.

## Why it matters
History turns experiments into assets. With context preserved, reproducing a result or finding a regression is straightforward.

## Implementation
We index runs by user and time, compress logs for storage, and stream results on demand to keep the page fast.

## What’s next
Filters by function, tags for runs, and export to file for audits and reports.`,
  },
  {
    date: "2025-10-11",
    title: "Profiles, follow system & live profit sharing",
    tags: ["Social", "Economy", "Launch"],
    bullets: [
      "Profiles are live — every creator now has a personal page to showcase their identity, stats, and published functions.",
      "The follow system is fully functional: users can follow and unfollow each other in real time, with live follower counts and @username search built into the catalog.",
      "Profit sharing is now active: every time a public function runs, its creator instantly earns their share — real-time revenue distribution is live.",
      "With this update, Functory connects people, visibility, and value — the network is officially alive.",
    ],
    details: `## What shipped
Creator profiles, real-time follow, and automatic revenue distribution for public runs.

## Why it matters
This is the core marketplace loop: build, get discovered, earn. Aligning incentives brings more high-quality functions to users.

## Under the hood
Follows update counters in real time. Revenue shares settle as runs complete, keeping balances accurate and timely.

## What’s next
Payouts, leaderboards, and featured collections to spotlight rising builders.`,
  },
  {
    date: "2025-10-09",
    title: "Public publishing & smarter discovery",
    tags: ["New features"],
    bullets: [
      "Publishing: developers can now share their creations with the world — public publishing is officially live.",
      "Discovery: added a clean, responsive search bar to the catalog, making it possible to find the right function or explore what others are building.",
      "Together, these features mark the start of Functory’s open network — where anyone can build, share, and run code in one place.",
    ],
    details: `## What shipped
Public publishing for creators and a simple, fast search for users to find functions.

## Why it matters
Supply and demand in the same place is the moment a marketplace starts compounding.

## Implementation
Publishing validates metadata and signatures, then promotes functions to the catalog. Search indexes titles, tags, and descriptions with typo tolerance.

## What’s next
Categories, tags you can follow, and trending lists driven by real usage signals.`,
  },
  {
    date: "2025-10-06",
    title: "Files I/O finalized + billing on execution",
    tags: ["New", "Improvement"],
    bullets: [
      "Storage: finalized upload & download flow for function-generated and function-consumed files (presigned links).",
      "Billing: per-execution charging during runs is now enabled.",
      "ResultViewer: download button now shows Preparing → Downloaded for better status clarity.",
    ],
    functions: [
      {
        name: "image-resizer",
        changes: [
          "Return payload stabilized as `_type: \"s3file\"` (schema v2).",
          "Improved presigned link generation pipeline.",
        ],
      },
    ],
    details: `## What shipped
Stable file flows for inputs and outputs, with presigned links across the stack. Billing now tallies usage as runs progress.

## Why it matters
Many useful functions read or write files. Reliability here unlocks real-world automation and fair pricing.

## Engineering notes
We standardized schemas for file references and hardened the signer used by remote executors. The viewer communicates progress clearly.

## What’s next
Webhook callbacks for completed outputs and resumable uploads for very large files.`,
  },
  {
    date: "2025-10-03",
    title: "Run feedback & logs",
    tags: ["New", "Improvement"],
    bullets: [
      "SSE stream: crisper first-byte and more consistent final result boundary.",
      "Logs: minor spacing/legibility tweaks.",
    ],
    details: `## What shipped
A quicker start to streamed runs and clearer log readability.

## Why it matters
Fast feedback loops help users trust that work is happening and understand outcomes when they arrive.

## What’s next
Structured log levels and collapsible sections for long traces.`,
  },
  {
    date: "2025-09-30",
    title: "Hello World! Waitlist Live Launch",
    tags: ["Launch"],
    bullets: [
      "Public site launched with live waitlist sign-up.",
      "Referral codes and confirmation emails activated.",
    ],
    details: `## What shipped
We opened the front door. A simple, fast landing page with waitlist, referrals, and confirmation emails.

## Why it matters
This marks the beginning of community-driven growth. Early signups guide what we build next and who we build it for.

## What’s next
Guided onboarding, a starter kit for first runs, and early access invites for builders who can stress test the system.`,
  },
];