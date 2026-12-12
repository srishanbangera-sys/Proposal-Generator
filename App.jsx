import { useEffect, useRef, useState } from "react";

/* ---------- Sample rates and services (edit here) ---------- */
const RATES = {
  post: { label: "Social media posts", quantity: 8, unitInr: 1000 },
  reel: { label: "Short-form reels", quantity: 4, unitInr: 1500 },
};

const SERVICES = {
  "social-media-management": {
    name: "Social Media Management",
    objective:
      "Build a consistent, recognisable presence on social media that brings new customers through the door and keeps regulars engaged.",
    scope: [
      "Content calendar planned around the client's offers and events",
      "Design and publishing of the posts and reels listed below",
      "Captions, hashtags and posting schedule",
      "Replies to comments and messages during business hours",
      "End-of-month performance summary",
    ],
    timeline: [
      { when: "Week 1", what: "Brand review, content calendar and approvals" },
      { when: "Week 2", what: "First batch of posts and reels goes live" },
      { when: "Week 3", what: "Second batch goes live; adjust based on early results" },
      { when: "Week 4", what: "Final batch and performance summary" },
    ],
    lineItems: [RATES.post, RATES.reel],
  },
};

const SAMPLE = {
  clientName: "Demo Café",
  serviceId: "social-media-management",
  budgetInr: "15000",
};

const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});
const formatInr = (n) => inr.format(n);

/* ---------- Pricing and validation ---------- */
function buildQuote(serviceId) {
  const service = SERVICES[serviceId];
  const items = service.lineItems.map((i) => ({
    ...i,
    amountInr: i.quantity * i.unitInr,
  }));
  const totalInr = items.reduce((sum, i) => sum + i.amountInr, 0);
  return { service, items, totalInr };
}

function parseBudget(raw) {
  const cleaned = String(raw ?? "").replace(/[\s,₹]/g, "");
  if (cleaned === "") return { error: "Enter your budget in rupees." };
  if (!/^-?\d+(\.\d+)?$/.test(cleaned))
    return { error: "Use numbers only, for example 15000." };
  const value = Number(cleaned);
  if (value <= 0) return { error: "Budget must be greater than zero." };
  return { value };
}

function validate({ clientName, serviceId, budgetInr }) {
  const errors = {};
  if (!clientName.trim()) errors.clientName = "Enter the client's name.";
  if (!serviceId || !SERVICES[serviceId]) errors.serviceId = "Choose a service.";
  const budget = parseBudget(budgetInr);
  if (budget.error) errors.budgetInr = budget.error;
  return { errors, budgetValue: budget.value };
}

/* ---------- Component ---------- */
export default function App() {
  const [clientName, setClientName] = useState("");
  const [serviceId, setServiceId] = useState("");
  const [budgetInr, setBudgetInr] = useState("");
  const [errors, setErrors] = useState({});
  const [preview, setPreview] = useState(null);
  const previewRef = useRef(null);

  useEffect(() => {
    if (preview && previewRef.current?.scrollIntoView) {
      previewRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [preview]);

  const change = (key, setter) => (e) => {
    setter(e.target.value);
    setPreview(null);
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const loadSample = () => {
    setClientName(SAMPLE.clientName);
    setServiceId(SAMPLE.serviceId);
    setBudgetInr(SAMPLE.budgetInr);
    setErrors({});
    setPreview(null);
  };

  const generate = () => {
    const { errors: found, budgetValue } = validate({ clientName, serviceId, budgetInr });
    setErrors(found);
    if (Object.keys(found).length > 0) {
      setPreview(null);
      return;
    }
    setPreview({
      clientName: clientName.trim(),
      serviceId,
      budgetInr: budgetValue,
    });
  };

  const onEnter = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      generate();
    }
  };

  const quote = preview ? buildQuote(preview.serviceId) : null;
  const overBy = quote ? quote.totalInr - preview.budgetInr : 0;

  return (
    <div className="auraa-app">
      <style>{CSS}</style>

      <header className="aa-header">
        <div className="aa-logo" aria-label="Auraa logo placeholder">Auraa logo</div>
        <div>
          <h1>Proposal Generator</h1>
          <p className="aa-sub">Enter the client details to preview a proposal.</p>
        </div>
      </header>

      <main className="aa-grid">
        <section className="aa-panel" aria-labelledby="aa-details">
          <h2 id="aa-details">Client details</h2>

          <div className="aa-field">
            <label htmlFor="aa-client">Client name</label>
            <input
              id="aa-client"
              type="text"
              value={clientName}
              onChange={change("clientName", setClientName)}
              onKeyDown={onEnter}
              autoComplete="off"
              aria-invalid={Boolean(errors.clientName)}
              aria-describedby={errors.clientName ? "aa-client-err" : undefined}
            />
            {errors.clientName && (
              <p id="aa-client-err" className="aa-error" role="alert">{errors.clientName}</p>
            )}
          </div>

          <div className="aa-field">
            <label htmlFor="aa-service">Service</label>
            <select
              id="aa-service"
              value={serviceId}
              onChange={change("serviceId", setServiceId)}
              aria-invalid={Boolean(errors.serviceId)}
              aria-describedby={errors.serviceId ? "aa-service-err" : undefined}
            >
              <option value="">Select a service</option>
              {Object.entries(SERVICES).map(([id, s]) => (
                <option key={id} value={id}>{s.name}</option>
              ))}
            </select>
            {errors.serviceId && (
              <p id="aa-service-err" className="aa-error" role="alert">{errors.serviceId}</p>
            )}
          </div>

          <div className="aa-field">
            <label htmlFor="aa-budget">Budget (INR)</label>
            <div className="aa-money">
              <span aria-hidden="true">₹</span>
              <input
                id="aa-budget"
                type="text"
                inputMode="decimal"
                value={budgetInr}
                onChange={change("budgetInr", setBudgetInr)}
                onKeyDown={onEnter}
                autoComplete="off"
                aria-invalid={Boolean(errors.budgetInr)}
                aria-describedby={errors.budgetInr ? "aa-budget-err" : undefined}
              />
            </div>
            {errors.budgetInr && (
              <p id="aa-budget-err" className="aa-error" role="alert">{errors.budgetInr}</p>
            )}
          </div>

          <div className="aa-actions">
            <button type="button" className="aa-btn aa-btn-primary" onClick={generate}>
              Generate preview
            </button>
            <button type="button" className="aa-btn aa-btn-ghost" onClick={loadSample}>
              Load sample
            </button>
          </div>
        </section>

        <section className="aa-preview-col" aria-live="polite" ref={previewRef}>
          {!quote ? (
            <div className="aa-empty">
              <p>Your proposal preview will appear here.</p>
              <p className="aa-muted">Fill in the details, or load the sample, then choose Generate preview.</p>
            </div>
          ) : (
            <article className="aa-doc" aria-label="Proposal preview">
              <div className="aa-doc-top">
                <div className="aa-logo" aria-label="Auraa logo placeholder">Auraa logo</div>
                <div className="aa-doc-title">
                  <h2>Proposal</h2>
                  <p className="aa-muted">Prepared for {preview.clientName}</p>
                </div>
              </div>

              <dl className="aa-meta">
                <div><dt>Client</dt><dd>{preview.clientName}</dd></div>
                <div><dt>Service</dt><dd>{quote.service.name}</dd></div>
                <div><dt>Client budget</dt><dd>{formatInr(preview.budgetInr)}</dd></div>
              </dl>

              <h3>Objective</h3>
              <p>{quote.service.objective}</p>

              <h3>Scope</h3>
              <ul>
                {quote.service.scope.map((s) => <li key={s}>{s}</li>)}
              </ul>

              <h3>Timeline: one month</h3>
              <ol className="aa-timeline">
                {quote.service.timeline.map((t) => (
                  <li key={t.when}><strong>{t.when}</strong><span>{t.what}</span></li>
                ))}
              </ol>

              <h3>Pricing</h3>
              <div className="aa-table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Item</th>
                      <th scope="col" className="num">Qty</th>
                      <th scope="col" className="num">Rate</th>
                      <th scope="col" className="num">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {quote.items.map((i) => (
                      <tr key={i.label}>
                        <td>{i.label}</td>
                        <td className="num">{i.quantity}</td>
                        <td className="num">{formatInr(i.unitInr)}</td>
                        <td className="num">{formatInr(i.amountInr)}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th scope="row" colSpan={3}>Total quote</th>
                      <td className="num">{formatInr(quote.totalInr)}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>

              {overBy > 0 ? (
                <p className="aa-warn" role="alert">
                  This quote is {formatInr(overBy)} over the client's budget of {formatInr(preview.budgetInr)}.
                  The quote is based on the service rates, not the budget.
                </p>
              ) : (
                <p className="aa-ok">
                  This quote is within the client's budget of {formatInr(preview.budgetInr)}.
                </p>
              )}
            </article>
          )}
        </section>
      </main>
    </div>
  );
}

/* ---------- Styles (scoped to .auraa-app) ---------- */
const CSS = `
.auraa-app {
  --ink: #1d2433;
  --muted: #5d6678;
  --line: #d5dae4;
  --bg: #eef1f6;
  --paper: #ffffff;
  --accent: #34509a;
  --accent-ink: #ffffff;
  --err: #b3261e;
  --warn-bg: #fdf0e1;
  --warn-line: #c76a00;
  --ok-bg: #e8f3ec;
  --ok-ink: #1f6b3a;
  box-sizing: border-box;
  min-height: 100vh;
  padding: 24px 16px 48px;
  background: var(--bg);
  color: var(--ink);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  line-height: 1.5;
}
.auraa-app *, .auraa-app *::before, .auraa-app *::after { box-sizing: border-box; }
.auraa-app h1, .auraa-app h2, .auraa-app h3 {
  font-family: Georgia, "Times New Roman", serif;
  font-weight: 700;
  margin: 0;
  line-height: 1.2;
}
.auraa-app h1 { font-size: 1.75rem; }
.auraa-app h2 { font-size: 1.25rem; }
.auraa-app h3 { font-size: 1.05rem; margin: 24px 0 8px; }
.auraa-app p { margin: 0 0 8px; }
.auraa-app .aa-header, .auraa-app .aa-grid { max-width: 1080px; margin: 0 auto; }
.auraa-app .aa-header { display: flex; align-items: center; gap: 16px; margin-bottom: 24px; }
.auraa-app .aa-sub, .auraa-app .aa-muted { color: var(--muted); margin: 0; }
.auraa-app .aa-logo {
  flex: none; width: 96px; height: 48px; display: grid; place-items: center;
  border: 2px dashed var(--muted); border-radius: 8px; color: var(--muted);
  font-size: 0.8rem; text-align: center; background: rgba(255,255,255,0.5);
}
.auraa-app .aa-grid { display: grid; gap: 24px; grid-template-columns: 1fr; align-items: start; }
@media (min-width: 880px) {
  .auraa-app .aa-grid { grid-template-columns: 340px 1fr; }
  .auraa-app .aa-panel { position: sticky; top: 24px; }
}
.auraa-app .aa-panel, .auraa-app .aa-doc, .auraa-app .aa-empty {
  background: var(--paper); border: 1px solid var(--line); border-radius: 12px; padding: 20px;
}
.auraa-app .aa-empty { border-style: dashed; color: var(--ink); }
.auraa-app .aa-field { margin-top: 16px; }
.auraa-app label { display: block; font-weight: 600; margin-bottom: 6px; }
.auraa-app input, .auraa-app select {
  width: 100%; min-height: 44px; padding: 10px 12px; font: inherit; color: var(--ink);
  background: #fff; border: 1px solid #98a1b3; border-radius: 8px;
}
.auraa-app input[aria-invalid="true"], .auraa-app select[aria-invalid="true"] {
  border-color: var(--err); border-width: 2px;
}
.auraa-app .aa-money { position: relative; }
.auraa-app .aa-money span { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--muted); }
.auraa-app .aa-money input { padding-left: 28px; }
.auraa-app .aa-error { color: var(--err); margin: 6px 0 0; font-size: 0.9rem; }
.auraa-app .aa-actions { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 24px; }
.auraa-app .aa-btn {
  min-height: 44px; padding: 10px 18px; font: inherit; font-weight: 600; border-radius: 8px;
  cursor: pointer; border: 2px solid var(--accent);
}
.auraa-app .aa-btn-primary { background: var(--accent); color: var(--accent-ink); }
.auraa-app .aa-btn-ghost { background: transparent; color: var(--accent); }
.auraa-app input:focus-visible, .auraa-app select:focus-visible, .auraa-app .aa-btn:focus-visible {
  outline: 3px solid #f2b705; outline-offset: 2px;
}
.auraa-app .aa-doc-top { display: flex; align-items: center; gap: 16px; padding-bottom: 16px; border-bottom: 2px solid var(--ink); }
.auraa-app .aa-meta { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); margin: 16px 0 0; }
.auraa-app .aa-meta dt { color: var(--muted); font-size: 0.85rem; }
.auraa-app .aa-meta dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
.auraa-app ul { margin: 0; padding-left: 20px; }
.auraa-app .aa-timeline { list-style: none; margin: 0; padding: 0; }
.auraa-app .aa-timeline li { display: grid; grid-template-columns: 72px 1fr; gap: 12px; padding: 8px 0; border-top: 1px solid var(--line); }
.auraa-app .aa-table-wrap { overflow-x: auto; }
.auraa-app table { width: 100%; border-collapse: collapse; min-width: 420px; }
.auraa-app th, .auraa-app td { padding: 10px 8px; text-align: left; border-bottom: 1px solid var(--line); }
.auraa-app .num { text-align: right; white-space: nowrap; }
.auraa-app tfoot th, .auraa-app tfoot td { font-weight: 700; border-bottom: 0; border-top: 2px solid var(--ink); }
.auraa-app .aa-warn, .auraa-app .aa-ok { margin-top: 16px; padding: 12px 14px; border-radius: 8px; }
.auraa-app .aa-warn { background: var(--warn-bg); border-left: 4px solid var(--warn-line); }
.auraa-app .aa-ok { background: var(--ok-bg); color: var(--ok-ink); }
`;
