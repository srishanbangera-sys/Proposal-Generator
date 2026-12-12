import { useEffect, useRef, useState } from "react";
import "./app.css";

const FALLBACK_SERVICES = [
  { id: "social-media-management", name: "Social Media Management" },
];

const PRICING_MODES = [
  {
    id: "standard",
    label: "Standard package",
    hint: "Always quotes Standard (8 posts + 4 reels)",
  },
  {
    id: "fit_to_budget",
    label: "Fit to budget",
    hint: "Selects the best-fitting curated tier",
  },
];

const SAMPLE = {
  clientName: "Demo Café",
  serviceId: "social-media-management",
  budgetInr: "15000",
  pricingMode: "standard",
};

/* ---------- Client-side pre-validation (mirrors server rules) ---------- */
function validateInputs({ clientName, serviceId, budgetInr, pricingMode }, services) {
  const errors = {};
  if (!clientName.trim()) {
    errors.clientName = "Enter the client's name.";
  }

  const validServiceIds = new Set(services.map((service) => service.id));
  if (!serviceId || !validServiceIds.has(serviceId)) {
    errors.serviceId = "Choose a service.";
  }

  const validModes = new Set(PRICING_MODES.map((mode) => mode.id));
  if (!validModes.has(pricingMode)) {
    errors.pricingMode = "Choose Standard package or Fit to budget.";
  }

  const cleaned = String(budgetInr ?? "").replace(/[\s,₹]/g, "");
  if (cleaned === "") {
    errors.budgetInr = "Enter the client's budget in rupees.";
  } else if (!/^[+-]?\d+(?:\.\d+)?$/.test(cleaned)) {
    errors.budgetInr = "Use numbers only, for example 15000.";
  } else {
    const value = Number(cleaned);
    if (!Number.isFinite(value) || value <= 0) {
      errors.budgetInr = "Budget must be greater than zero.";
    } else if (/\.\d{3,}$/.test(cleaned)) {
      errors.budgetInr = "Use at most two decimal places for budget in rupees.";
    }
  }

  return errors;
}

function parseFilename(dispositionHeader) {
  if (!dispositionHeader) return "auraa-proposal.pdf";
  const match = dispositionHeader.match(/filename="?([^";]+)"?/i);
  return match?.[1]?.trim() || "auraa-proposal.pdf";
}

async function readErrorPayload(response, fallbackMessage) {
  try {
    const contentType = response.headers.get("content-type") || "";
    if (contentType.toLowerCase().includes("application/json")) {
      const data = await response.json();
      return {
        detail: typeof data?.detail === "string" ? data.detail : fallbackMessage,
        errors: data?.errors && typeof data.errors === "object" ? data.errors : null,
      };
    }
  } catch {
    // Fall back to generic message when response body cannot be parsed as JSON.
  }
  return { detail: fallbackMessage, errors: null };
}

function Wordmark() {
  return (
    <div className="aa-wordmark" aria-label="Auraa placeholder wordmark">
      <span className="aa-wordmark-name">AURAA</span>
      <span className="aa-wordmark-tag">Wordmark placeholder</span>
    </div>
  );
}

/* ---------- Component ---------- */
export default function App() {
  const [services, setServices] = useState(FALLBACK_SERVICES);
  const [clientName, setClientName] = useState("");
  const [serviceId, setServiceId] = useState("");
  const [budgetInr, setBudgetInr] = useState("");
  const [pricingMode, setPricingMode] = useState("standard");
  const [errors, setErrors] = useState({});
  const [preview, setPreview] = useState(null);
  const [requestError, setRequestError] = useState("");
  const [pdfError, setPdfError] = useState("");
  const [isGeneratingPreview, setIsGeneratingPreview] = useState(false);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  const previewRef = useRef(null);
  const requestGenRef = useRef(0);
  const previewAbortRef = useRef(null);
  const pdfAbortRef = useRef(null);
  const isPreviewPendingRef = useRef(false);
  const isPdfPendingRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/services", { signal: controller.signal })
      .then((res) => (res.ok ? res.json() : null))
      .then((items) => {
        if (Array.isArray(items) && items.length > 0) {
          setServices(items);
        }
      })
      .catch(() => {
        // Keep fallback catalogue when offline or aborted on unmount.
      });

    return () => {
      controller.abort();
      previewAbortRef.current?.abort();
      pdfAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (
      preview &&
      typeof window !== "undefined" &&
      window.innerWidth < 880 &&
      previewRef.current?.scrollIntoView
    ) {
      previewRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [preview]);

  const invalidatePendingAndPreview = () => {
    requestGenRef.current += 1;
    previewAbortRef.current?.abort();
    pdfAbortRef.current?.abort();
    isPreviewPendingRef.current = false;
    isPdfPendingRef.current = false;
    setIsGeneratingPreview(false);
    setIsDownloadingPdf(false);
    setPreview(null);
    setRequestError("");
    setPdfError("");
  };

  const handleChange = (key, setter) => (e) => {
    setter(e.target.value);
    invalidatePendingAndPreview();
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const loadSample = () => {
    invalidatePendingAndPreview();
    setClientName(SAMPLE.clientName);
    setServiceId(SAMPLE.serviceId);
    setBudgetInr(SAMPLE.budgetInr);
    setPricingMode(SAMPLE.pricingMode);
    setErrors({});
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isPreviewPendingRef.current || isPdfPendingRef.current) {
      return;
    }

    const found = validateInputs(
      { clientName, serviceId, budgetInr, pricingMode },
      services
    );
    setErrors(found);
    setRequestError("");
    setPdfError("");

    if (Object.keys(found).length > 0) {
      setPreview(null);
      return;
    }

    const requestGen = requestGenRef.current;
    const controller = new AbortController();
    previewAbortRef.current = controller;
    isPreviewPendingRef.current = true;
    setIsGeneratingPreview(true);

    try {
      const response = await fetch("/api/proposals/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ clientName, serviceId, budgetInr, pricingMode }),
        signal: controller.signal,
      });

      if (requestGen !== requestGenRef.current) return;

      if (!response.ok) {
        const errPayload = await readErrorPayload(
          response,
          "Could not generate proposal preview. Please try again."
        );
        if (requestGen !== requestGenRef.current) return;

        setPreview(null);
        if (errPayload.errors && Object.keys(errPayload.errors).length > 0) {
          setErrors(errPayload.errors);
        } else {
          setRequestError(errPayload.detail);
        }
        return;
      }

      const data = await response.json();
      if (requestGen !== requestGenRef.current) return;

      setErrors({});
      setPreview(data);
    } catch (err) {
      if (err?.name === "AbortError" || requestGen !== requestGenRef.current) {
        return;
      }
      setPreview(null);
      setRequestError(
        "Unable to reach the proposal service. Make sure the backend API is running."
      );
    } finally {
      if (requestGen === requestGenRef.current) {
        isPreviewPendingRef.current = false;
        setIsGeneratingPreview(false);
      }
    }
  };

  const handleDownloadPdf = async () => {
    if (
      !preview ||
      !preview.hasEligiblePackage ||
      isPreviewPendingRef.current ||
      isPdfPendingRef.current
    ) {
      return;
    }

    const requestGen = requestGenRef.current;
    const controller = new AbortController();
    pdfAbortRef.current = controller;
    isPdfPendingRef.current = true;
    setIsDownloadingPdf(true);
    setPdfError("");

    try {
      const response = await fetch("/api/proposals/pdf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          clientName: preview.clientName,
          serviceId: preview.serviceId,
          budgetInr: preview.budgetInr,
          pricingMode: preview.pricingMode,
        }),
        signal: controller.signal,
      });

      if (requestGen !== requestGenRef.current) return;

      const contentType = (response.headers.get("content-type") || "").toLowerCase();
      if (!response.ok || !contentType.includes("application/pdf")) {
        const errPayload = await readErrorPayload(
          response,
          "Could not generate the PDF. Your preview is still valid; please try again."
        );
        if (requestGen !== requestGenRef.current) return;
        setPdfError(errPayload.detail);
        return;
      }

      const blob = await response.blob();
      if (requestGen !== requestGenRef.current) return;
      if (blob.size === 0) {
        setPdfError("Received an empty PDF file. Please try again.");
        return;
      }

      const filename = parseFilename(response.headers.get("content-disposition"));
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
    } catch (err) {
      if (err?.name === "AbortError" || requestGen !== requestGenRef.current) {
        return;
      }
      setPdfError(
        "Unable to download the PDF right now. Your preview is preserved; please try again."
      );
    } finally {
      if (requestGen === requestGenRef.current) {
        isPdfPendingRef.current = false;
        setIsDownloadingPdf(false);
      }
    }
  };

  const isBusy = isGeneratingPreview || isDownloadingPdf;
  const canDownloadPdf = Boolean(preview && preview.hasEligiblePackage) && !isBusy;

  return (
    <div className="auraa-app">
      <header className="aa-header">
        <Wordmark />
        <div>
          <h1>Proposal Generator</h1>
          <p className="aa-sub">
            Prepare an agency proposal with curated demo packages, budget fit checks, and A4 PDF export.
          </p>
        </div>
      </header>

      <main className="aa-grid">
        <section className="aa-panel" aria-labelledby="aa-details">
          <h2 id="aa-details">Client details</h2>
          <p className="aa-panel-lead">
            Load the sample or enter details, choose a package mode, generate a preview, then download the PDF.
          </p>

          <form onSubmit={handleSubmit} noValidate aria-busy={isBusy}>
            <div className="aa-field">
              <label htmlFor="aa-client">Client name</label>
              <input
                id="aa-client"
                name="clientName"
                type="text"
                placeholder="e.g. Demo Café"
                value={clientName}
                onChange={handleChange("clientName", setClientName)}
                autoComplete="off"
                aria-invalid={Boolean(errors.clientName)}
                aria-describedby={errors.clientName ? "aa-client-err" : undefined}
              />
              {errors.clientName && (
                <p id="aa-client-err" className="aa-error" role="alert">
                  {errors.clientName}
                </p>
              )}
            </div>

            <div className="aa-field">
              <label htmlFor="aa-service">Service</label>
              <select
                id="aa-service"
                name="serviceId"
                value={serviceId}
                onChange={handleChange("serviceId", setServiceId)}
                aria-invalid={Boolean(errors.serviceId)}
                aria-describedby={errors.serviceId ? "aa-service-err" : undefined}
              >
                <option value="">Select a service</option>
                {services.map((service) => (
                  <option key={service.id} value={service.id}>
                    {service.name}
                  </option>
                ))}
              </select>
              {errors.serviceId && (
                <p id="aa-service-err" className="aa-error" role="alert">
                  {errors.serviceId}
                </p>
              )}
            </div>

            <div className="aa-field">
              <label htmlFor="aa-budget">Budget (INR)</label>
              <div className="aa-money">
                <span aria-hidden="true">₹</span>
                <input
                  id="aa-budget"
                  name="budgetInr"
                  type="text"
                  inputMode="decimal"
                  placeholder="15000"
                  value={budgetInr}
                  onChange={handleChange("budgetInr", setBudgetInr)}
                  autoComplete="off"
                  aria-invalid={Boolean(errors.budgetInr)}
                  aria-describedby={errors.budgetInr ? "aa-budget-err" : undefined}
                />
              </div>
              {errors.budgetInr && (
                <p id="aa-budget-err" className="aa-error" role="alert">
                  {errors.budgetInr}
                </p>
              )}
            </div>

            <fieldset className="aa-field aa-mode-fieldset">
              <legend className="aa-legend">Package mode</legend>
              <div className="aa-mode-group">
                {PRICING_MODES.map((mode) => (
                  <label
                    key={mode.id}
                    className={`aa-mode-option${pricingMode === mode.id ? " is-selected" : ""}`}
                  >
                    <input
                      type="radio"
                      name="pricingMode"
                      value={mode.id}
                      checked={pricingMode === mode.id}
                      onChange={handleChange("pricingMode", setPricingMode)}
                    />
                    <span className="aa-mode-title">{mode.label}</span>
                    <span className="aa-mode-hint">{mode.hint}</span>
                  </label>
                ))}
              </div>
              {errors.pricingMode && (
                <p id="aa-mode-err" className="aa-error" role="alert">
                  {errors.pricingMode}
                </p>
              )}
            </fieldset>

            <div className="aa-actions">
              <button
                type="button"
                className="aa-btn aa-btn-ghost"
                onClick={loadSample}
                disabled={isBusy}
              >
                Load sample
              </button>
              <button
                type="submit"
                className="aa-btn aa-btn-primary"
                disabled={isBusy}
              >
                {isGeneratingPreview ? "Generating preview..." : "Generate preview"}
              </button>
              <button
                type="button"
                className="aa-btn aa-btn-secondary"
                onClick={handleDownloadPdf}
                disabled={!canDownloadPdf}
                title={
                  canDownloadPdf
                    ? "Download client-ready A4 PDF"
                    : "Generate an eligible preview first to enable PDF download"
                }
              >
                {isDownloadingPdf ? "Preparing PDF..." : "Download PDF"}
              </button>
            </div>

            {!preview && !isGeneratingPreview && (
              <p className="aa-hint">
                Generate a fresh preview to unlock PDF download.
              </p>
            )}

            {preview && !preview.hasEligiblePackage && !isGeneratingPreview && (
              <p className="aa-hint">
                PDF download is disabled because no curated package fits this budget.
              </p>
            )}

            {requestError && (
              <p className="aa-banner-error" role="alert">
                {requestError}
              </p>
            )}

            {pdfError && (
              <p className="aa-banner-error" role="alert">
                {pdfError}
              </p>
            )}
          </form>
        </section>

        <section className="aa-preview-col" aria-live="polite" ref={previewRef}>
          {isGeneratingPreview ? (
            <div className="aa-empty" role="status">
              <p className="aa-empty-title">Generating proposal preview…</p>
              <p className="aa-muted">
                Selecting the matching demo package and itemized service rates.
              </p>
            </div>
          ) : !preview ? (
            <div className="aa-empty">
              <p className="aa-empty-title">No proposal preview yet</p>
              <p className="aa-muted">
                Choose <strong>Load sample</strong> or enter client details, select{" "}
                <strong>Generate preview</strong>, and then choose{" "}
                <strong>Download PDF</strong>.
              </p>
            </div>
          ) : !preview.hasEligiblePackage ? (
            <article className="aa-doc aa-ineligible" aria-label="No eligible package">
              <div className="aa-doc-top">
                <div className="aa-doc-brand">
                  <Wordmark />
                  <div className="aa-doc-title">
                    <h2>No eligible package</h2>
                    <p className="aa-muted">Prepared for {preview.clientName}</p>
                  </div>
                </div>
                {preview.isSample && (
                  <span className="aa-sample-badge">Sample proposal</span>
                )}
              </div>

              <dl className="aa-meta">
                <div>
                  <dt>Client</dt>
                  <dd>{preview.clientName}</dd>
                </div>
                <div>
                  <dt>Service</dt>
                  <dd>{preview.serviceName}</dd>
                </div>
                <div>
                  <dt>Client budget</dt>
                  <dd>{preview.budgetFormatted}</dd>
                </div>
                <div>
                  <dt>Minimum package</dt>
                  <dd>
                    {preview.minimumTierName} ({preview.minimumPackageFormatted})
                  </dd>
                </div>
              </dl>

              <div className="aa-warn" role="alert">
                <p className="aa-ineligible-lead">
                  No curated demo package fits a budget of{" "}
                  <strong>{preview.budgetFormatted}</strong>.
                </p>
                <p className="aa-ineligible-detail">
                  The minimum package is <strong>{preview.minimumTierName}</strong> at{" "}
                  <strong>{preview.minimumPackageFormatted}</strong> — this budget is{" "}
                  <strong>{preview.shortfallFormatted} short</strong>. Increase the
                  budget to at least {preview.minimumPackageFormatted}, or switch to{" "}
                  <strong>Standard package</strong> to preview the full quote with an
                  over-budget comparison.
                </p>
              </div>
            </article>
          ) : (
            <article className="aa-doc" aria-label="Proposal preview">
              <div className="aa-doc-top">
                <div className="aa-doc-brand">
                  <Wordmark />
                  <div className="aa-doc-title">
                    <h2>Proposal</h2>
                    <p className="aa-muted">Prepared for {preview.clientName}</p>
                  </div>
                </div>
                {preview.isSample && (
                  <span className="aa-sample-badge">Sample proposal</span>
                )}
              </div>

              <dl className="aa-meta">
                <div>
                  <dt>Client</dt>
                  <dd>{preview.clientName}</dd>
                </div>
                <div>
                  <dt>Service</dt>
                  <dd>{preview.serviceName}</dd>
                </div>
                <div>
                  <dt>Selected package</dt>
                  <dd>{preview.selectedTierName}</dd>
                </div>
                <div>
                  <dt>Client budget</dt>
                  <dd>{preview.budgetFormatted}</dd>
                </div>
              </dl>

              {preview.selectedTierSummary && (
                <p className="aa-tier-summary">
                  <strong>{preview.selectedTierName} package:</strong>{" "}
                  {preview.selectedTierSummary}
                </p>
              )}

              {preview.reductionSummary && (
                <p className="aa-tier-note">
                  <strong>Recommended fit vs. Standard:</strong>{" "}
                  {preview.reductionSummary} compared with Standard. (Internal
                  comparison is omitted from the client-facing PDF.)
                </p>
              )}

              <h3>Objective</h3>
              <p>{preview.objective}</p>

              <h3>Scope &amp; deliverables</h3>
              <ul className="aa-scope-list">
                {preview.deliverables.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>

              <h3>Timeline: {preview.durationLabel}</h3>
              <ol className="aa-timeline">
                {preview.timeline.map((step) => (
                  <li key={step.when}>
                    <strong>{step.when}</strong>
                    <span>{step.what}</span>
                  </li>
                ))}
              </ol>

              <h3>Pricing (demo rates)</h3>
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
                    {preview.lineItems.map((item) => (
                      <tr key={item.id || item.label}>
                        <td>{item.label}</td>
                        <td className="num">{item.quantity}</td>
                        <td className="num">{item.unitPriceFormatted}</td>
                        <td className="num">{item.amountFormatted}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th scope="row" colSpan={3}>
                        Total quote
                      </th>
                      <td className="num">{preview.totalFormatted}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>
              <p className="aa-demo-note">
                Demo unit rates: ₹1,000/post and ₹1,500/reel.
              </p>

              {preview.isOverBudget ? (
                <p className="aa-warn" role="alert">
                  This quote is {preview.overBudgetFormatted} over the client's budget of{" "}
                  {preview.budgetFormatted}. The quote is based on the demo service
                  rates, not the budget. (Not shown in the client-facing PDF.)
                </p>
              ) : (
                <p className="aa-ok">
                  This quote is within the client's budget of {preview.budgetFormatted} (
                  <strong>{preview.budgetRemainingFormatted} remaining</strong>). (Budget
                  comparison is not shown in the client-facing PDF.)
                </p>
              )}
            </article>
          )}
        </section>
      </main>
    </div>
  );
}
