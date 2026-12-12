import { useRef, useState } from "react";
import { Wordmark } from "./ProposalWorkspace.jsx";
import workspace from "../assets/proposal-workspace.webp";
import {
  ArrowRightIcon,
  BriefIcon,
  CheckSealIcon,
  LockIcon,
  SlidersIcon,
} from "./Icons.jsx";
import { useScrollMetrics, useScrollReveal } from "./motion.js";

const WORKFLOW_STEPS = [
  {
    num: "01",
    type: "brief",
    title: "Build your brief",
    description:
      "Set the client objective, choose a service and map out delivery milestones in one structured form.",
    Icon: BriefIcon,
  },
  {
    num: "02",
    type: "estimate",
    title: "Compare the estimate",
    description:
      "Switch between Standard and Fit to budget packages, refine deliverable quantities and check live server-calculated totals.",
    Icon: SlidersIcon,
  },
  {
    num: "03",
    type: "approval",
    title: "Get the approved PDF",
    description:
      "Submit for agency review, resolve any requested edits and download the locked, client-ready A4 PDF quote.",
    Icon: CheckSealIcon,
  },
];

const SHOWCASE_SCENARIOS = [
  {
    id: "fit-10k",
    tab: "₹10,000 Fit to budget",
    service: "Social Media Management",
    budget: "₹10,000",
    tier: "Growth package",
    total: "₹9,000",
    note: "₹1,000 remaining • 2 fewer posts & 2 fewer reels vs. Standard",
    items: [
      { label: "Social media posts", qty: "6 × ₹1,000", amount: "₹6,000", pct: 67 },
      { label: "Short-form reels", qty: "2 × ₹1,500", amount: "₹3,000", pct: 33 },
    ],
  },
  {
    id: "std-15k",
    tab: "₹15,000 Standard",
    service: "Social Media Management",
    budget: "₹15,000",
    tier: "Standard package",
    total: "₹14,000",
    note: "₹1,000 left in budget • Full monthly social scope",
    items: [
      { label: "Social media posts", qty: "8 × ₹1,000", amount: "₹8,000", pct: 57 },
      { label: "Short-form reels", qty: "4 × ₹1,500", amount: "₹6,000", pct: 43 },
    ],
  },
  {
    id: "web-15k",
    tab: "Website Landing Page",
    service: "Website Landing Page",
    budget: "₹15,000",
    tier: "Growth package",
    total: "₹13,000",
    note: "₹2,000 left in budget • Design, build & conversion sections",
    items: [
      { label: "Landing page sections", qty: "5 × ₹1,800", amount: "₹9,000", pct: 69 },
      { label: "Custom icons & illustrations", qty: "4 × ₹1,000", amount: "₹4,000", pct: 31 },
    ],
  },
];

const PIPELINE_STAGES = [
  {
    stage: "Draft",
    owner: "Client",
    tone: "neutral",
    summary: "Save estimates while refining objectives, delivery timeline and package quantities.",
  },
  {
    stage: "In review",
    owner: "Submitted",
    tone: "accent",
    summary: "Submission locks edits cleanly while the agency reviews scope, feasibility and notes.",
  },
  {
    stage: "Changes requested",
    owner: "Feedback",
    tone: "warn",
    summary: "Public feedback reaches the client while private agency notes stay strictly internal.",
  },
  {
    stage: "Approved PDF",
    owner: "Locked snapshot",
    tone: "ok",
    summary: "Approval freezes prices, scope and approver details so future rate edits never alter issued PDFs.",
  },
];

export default function LandingPage({ onSignIn }) {
  const rootRef = useRef(null);
  const preview = useRef(null);
  const folioRef = useRef(null);
  const [activeScenarioId, setActiveScenarioId] = useState(SHOWCASE_SCENARIOS[0].id);

  useScrollReveal(rootRef, []);
  const isScrolled = useScrollMetrics(rootRef, true);

  const activeScenario =
    SHOWCASE_SCENARIOS.find((item) => item.id === activeScenarioId) ||
    SHOWCASE_SCENARIOS[0];

  const handleFolioPointerMove = (e) => {
    const el = folioRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    el.style.setProperty("--tilt-y", `${(x * 10).toFixed(2)}deg`);
    el.style.setProperty("--tilt-x", `${(-y * 10).toFixed(2)}deg`);
  };

  const handleFolioPointerLeave = () => {
    const el = folioRef.current;
    if (!el) return;
    el.style.setProperty("--tilt-y", "0deg");
    el.style.setProperty("--tilt-x", "0deg");
  };

  const handleDialogBackdropClick = (e) => {
    if (e.target === preview.current) {
      preview.current.close();
    }
  };

  return (
    <div ref={rootRef} className="auraa-app aa-public">
      <div className="aa-scroll-track" aria-hidden="true">
        <div className="aa-scroll-fill" />
      </div>

      <header className={`aa-header aa-masthead aa-public-nav${isScrolled ? " is-scrolled" : ""}`}>
        <Wordmark />
        <nav aria-label="Public navigation">
          <a href="#workflow">How it works</a>
          <a href="#scoping">Scoping</a>
          <a href="#approval-loop">Review flow</a>
          <button type="button" className="aa-btn aa-btn-ghost" onClick={onSignIn}>
            Sign in
          </button>
        </nav>
      </header>

      <main className="aa-landing">
        <section className="aa-hero">
          <div className="aa-hero-copy" data-reveal="up" data-revealed="true">
            <span className="aa-eyebrow">
              <span className="aa-eyebrow-dot" aria-hidden="true" />
              Auraa Media • Proposal Studio
            </span>
            <h1>
              Your brief.
              <br />
              Your budget.
              <br />
              <em>Your proposal.</em>
            </h1>
            <p>
              Plan your next project with Auraa Media. Shape the scope, compare
              transparent package pricing and move cleanly from draft estimate to
              approved PDF.
            </p>
            <div className="aa-hero-cta-row">
              <button type="button" className="aa-btn aa-btn-primary aa-btn-pill" onClick={onSignIn}>
                Open proposal studio
                <ArrowRightIcon className="aa-btn-arrow" />
              </button>
              <a className="aa-btn aa-btn-ghost aa-btn-pill" href="#workflow">
                Explore workflow
              </a>
            </div>
            <ul className="aa-hero-pillars" aria-label="Studio highlights">
              <li>Fixed server-side INR rates</li>
              <li>Real-time budget fit</li>
              <li>Immutable approved PDFs</li>
            </ul>
          </div>

          <figure
            className="aa-product-shot"
            data-reveal="scale"
            data-revealed="true"
            onPointerMove={handleFolioPointerMove}
            onPointerLeave={handleFolioPointerLeave}
          >
            <div className="aa-folio-chip" aria-hidden="true">
              <span>Live quote</span>
              <strong>₹14,000</strong>
            </div>
            <div ref={folioRef} className="aa-folio-stack" aria-hidden="true">
              <div className="aa-folio-back" />
              <div className="aa-folio">
                <span className="aa-folio-imprint">Auraa Media</span>
                <div className="aa-orbit" />
                <strong>
                  Social media
                  <br />
                  proposal.
                </strong>
                <span className="aa-folio-client">Coastline Studio</span>
              </div>
            </div>
            <figcaption>
              <span>Sample proposal • Coastline Studio</span>
              <button
                type="button"
                className="aa-preview-trigger"
                onClick={() => preview.current?.showModal()}
              >
                See workspace
                <ArrowRightIcon className="aa-btn-arrow" />
              </button>
            </figcaption>
          </figure>

          <dialog
            className="aa-workspace-dialog"
            ref={preview}
            onClick={handleDialogBackdropClick}
            aria-labelledby="workspace-title"
          >
            <header>
              <div>
                <h2 id="workspace-title">Inside the proposal studio</h2>
                <p className="aa-muted">
                  Side-by-side brief editor, live budget calculation and itemized quote preview.
                </p>
              </div>
              <button
                type="button"
                className="aa-btn aa-btn-ghost"
                onClick={() => preview.current?.close()}
              >
                Close
              </button>
            </header>
            <img
              src={workspace}
              alt="Example project brief with a ₹15,000 budget, a ₹14,000 estimate and ₹1,000 remaining"
            />
          </dialog>
        </section>

        <section id="workflow" className="aa-workflow" data-reveal="up">
          <div className="aa-section-head">
            <span className="aa-section-kicker">Workflow</span>
            <h2>How proposals work</h2>
            <p className="aa-section-sub">
              Three calm steps from initial client brief to signed-off A4 document.
            </p>
          </div>
          <div className="aa-workflow-cards">
            {WORKFLOW_STEPS.map(({ num, type, title, description, Icon }, idx) => (
              <article
                key={type}
                data-reveal="up"
                style={{ "--reveal-delay": `${idx * 90}ms` }}
              >
                <div className="aa-card-top">
                  <span className={`aa-service-icon aa-icon-${type}`} aria-hidden="true">
                    <Icon />
                  </span>
                  <span className="aa-step-num">{num}</span>
                </div>
                <h3>{title}</h3>
                <p>{description}</p>
              </article>
            ))}
          </div>
        </section>

        <section id="scoping" className="aa-showcase" data-reveal="up">
          <div className="aa-showcase-copy">
            <span className="aa-section-kicker">Transparent quoting</span>
            <h2>Curated tiers that respect real budgets</h2>
            <p className="aa-section-sub">
              Choose Standard for full deliverables, or Fit to budget to surface the
              strongest package that fits comfortably without adding filler work.
            </p>
            <div className="aa-scenario-tabs" role="tablist" aria-label="Sample pricing modes">
              {SHOWCASE_SCENARIOS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={activeScenario.id === item.id}
                  className={`aa-scenario-tab${
                    activeScenario.id === item.id ? " is-active" : ""
                  }`}
                  onClick={() => setActiveScenarioId(item.id)}
                >
                  {item.tab}
                </button>
              ))}
            </div>
            <div className="aa-showcase-cta">
              <button type="button" className="aa-btn aa-btn-primary aa-btn-pill" onClick={onSignIn}>
                Customize your own scope
                <ArrowRightIcon className="aa-btn-arrow" />
              </button>
            </div>
          </div>

          <div className="aa-showcase-card" data-reveal="scale" style={{ "--reveal-delay": "110ms" }}>
            <div className="aa-showcase-card-top">
              <div>
                <span className="aa-showcase-tag">Sample studio output</span>
                <h3>{activeScenario.service}</h3>
              </div>
              <span className="aa-tier-badge">{activeScenario.tier}</span>
            </div>

            <div className="aa-showcase-metric">
              <div>
                <span>Estimated total</span>
                <strong>{activeScenario.total}</strong>
              </div>
              <div className="aa-showcase-budget">
                <span>Client budget</span>
                <b>{activeScenario.budget}</b>
              </div>
            </div>

            <p className="aa-showcase-note">{activeScenario.note}</p>

            <div className="aa-breakdown-list">
              {activeScenario.items.map((row) => (
                <div key={row.label} className="aa-breakdown-row">
                  <div className="aa-breakdown-meta">
                    <span>{row.label}</span>
                    <small>{row.qty}</small>
                    <strong>{row.amount}</strong>
                  </div>
                  <div className="aa-bar-track" aria-hidden="true">
                    <div className="aa-bar-fill" style={{ width: `${row.pct}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="approval-loop" className="aa-pipeline-section" data-reveal="up">
          <div className="aa-section-head">
            <span className="aa-section-kicker">Review loop</span>
            <h2>Every revision stays accountable</h2>
            <p className="aa-section-sub">
              Clients track progress clearly while agency admins keep internal notes
              and approved pricing snapshots cleanly separated.
            </p>
          </div>
          <div className="aa-pipeline-grid">
            {PIPELINE_STAGES.map((item, idx) => (
              <article
                key={item.stage}
                className="aa-pipeline-card"
                data-reveal="up"
                style={{ "--reveal-delay": `${idx * 85}ms` }}
              >
                <div className="aa-pipeline-head">
                  <span className={`aa-pill-tone aa-tone-${item.tone}`}>{item.owner}</span>
                  <span className="aa-step-num">0{idx + 1}</span>
                </div>
                <h3>{item.stage}</h3>
                <p>{item.summary}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="aa-cta-band" data-reveal="scale">
          <div className="aa-cta-orbit" aria-hidden="true" />
          <div className="aa-cta-content">
            <span className="aa-cta-badge">
              <LockIcon />
              Client &amp; agency portal
            </span>
            <h2>Ready to shape your next proposal?</h2>
            <p>
              Sign in with your Auraa workspace account to draft an estimate, review
              feedback or lock a client-ready PDF.
            </p>
            <div className="aa-cta-actions">
              <button type="button" className="aa-btn aa-btn-light aa-btn-pill" onClick={onSignIn}>
                Open proposal studio
                <ArrowRightIcon className="aa-btn-arrow" />
              </button>
              <button
                type="button"
                className="aa-btn aa-btn-outline-light aa-btn-pill"
                onClick={() => preview.current?.showModal()}
              >
                Inspect sample workspace
              </button>
            </div>
          </div>
        </section>
      </main>

      <footer className="aa-public-footer">
        <div className="aa-footer-inner">
          <Wordmark />
          <p className="aa-muted">
            Deterministic proposal scoping, review &amp; A4 PDF approval workflow.
          </p>
          <a className="aa-back-top" href="#">
            Back to top ↑
          </a>
        </div>
      </footer>
    </div>
  );
}
