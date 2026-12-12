import { useEffect, useRef, useState } from "react";
import "./app.css";

const FALLBACK_SERVICES = [
  {
    id: "social-media-management",
    name: "Social Media Management",
    durationLabel: "one month",
    demoRatesNote: "Demo unit rates: ₹1,000/post and ₹1,500/reel.",
    defaultObjective:
      "Build a consistent, recognisable presence on social media that brings new customers through the door and keeps regulars engaged.",
    defaultTimelineText: [
      "Week 1: Brand review, content calendar and approvals",
      "Week 2: First batch of posts and reels goes live",
      "Week 3: Second batch goes live; adjust based on early results",
      "Week 4: Final batch and performance summary",
    ].join("\n"),
  },
  {
    id: "website-landing-page",
    name: "Website Landing Page",
    durationLabel: "two weeks",
    demoRatesNote: "Demo unit rates: ₹2,000/section and ₹1,500/revision round.",
    defaultObjective:
      "Launch a fast, mobile-ready landing page that explains your core offer clearly and converts visitors into enquiries.",
    defaultTimelineText: [
      "Week 1: Discovery, messaging outline and page wireframe",
      "Week 2: Visual design, responsive build, revisions and launch handoff",
    ].join("\n"),
  },
];

const PRICING_MODES = [
  {
    id: "standard",
    label: "Standard package",
    hint: "Quotes the Standard tier for the chosen service",
  },
  {
    id: "fit_to_budget",
    label: "Fit to budget",
    hint: "Selects the highest curated tier within budget",
  },
];

function getDefaultValidUntil() {
  const date = new Date();
  date.setDate(date.getDate() + 14);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const SAMPLE_SERVICE = FALLBACK_SERVICES[0];

const SAMPLE = {
  clientName: "Demo Café",
  serviceId: SAMPLE_SERVICE.id,
  budgetInr: "15000",
  pricingMode: "standard",
  objective: SAMPLE_SERVICE.defaultObjective,
  timelineText: SAMPLE_SERVICE.defaultTimelineText,
};

/* ---------- Client-side pre-validation (mirrors server rules) ---------- */
function validateInputs(
  { clientName, serviceId, budgetInr, pricingMode, objective, timelineText, validUntil },
  services
) {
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

  if (!objective.trim()) {
    errors.objective = "Enter the proposal objective.";
  }

  const timelineLines = String(timelineText ?? "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (timelineLines.length === 0) {
    errors.timelineText = "Enter at least one delivery timeline milestone.";
  }

  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(validUntil ?? "").trim())) {
    errors.validUntil = "Choose a quote validity date.";
  }

  return errors;
}

function validateWholeQuantities(lineItems, draftInputs) {
  const parsed = {};
  for (const item of lineItems) {
    const raw = String(draftInputs[item.id] ?? item.quantity).trim();
    if (!/^\d+$/.test(raw)) {
      return {
        error: `Enter a whole number (0 or more) for ${item.label}.`,
        quantities: null,
      };
    }
    const qty = Number(raw);
    if (!Number.isSafeInteger(qty) || qty < 0 || qty > 1000) {
      return {
        error: `Enter a whole number between 0 and 1000 for ${item.label}.`,
        quantities: null,
      };
    }
    parsed[item.id] = qty;
  }

  const totalQty = Object.values(parsed).reduce((sum, n) => sum + n, 0);
  if (totalQty <= 0) {
    return {
      error: "Keep at least one deliverable with a quantity of 1 or more.",
      quantities: null,
    };
  }

  return { error: "", quantities: parsed };
}

function buildDraftInputs(lineItems) {
  const drafts = {};
  for (const item of lineItems || []) {
    drafts[item.id] = String(item.quantity);
  }
  return drafts;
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
  const [objective, setObjective] = useState("");
  const [timelineText, setTimelineText] = useState("");
  const [validUntil, setValidUntil] = useState(() => getDefaultValidUntil());

  const [errors, setErrors] = useState({});
  const [preview, setPreview] = useState(null);
  const [quantityInputs, setQuantityInputs] = useState({});
  const [quantityError, setQuantityError] = useState("");
  const [requestError, setRequestError] = useState("");
  const [pdfError, setPdfError] = useState("");
  const [isGeneratingPreview, setIsGeneratingPreview] = useState(false);
  const [isUpdatingScope, setIsUpdatingScope] = useState(false);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  const previewRef = useRef(null);
  const requestGenRef = useRef(0);
  const scopeGenRef = useRef(0);
  const previewAbortRef = useRef(null);
  const scopeAbortRef = useRef(null);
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
      scopeAbortRef.current?.abort();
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
  }, [preview?.clientName, preview?.serviceId, preview?.hasEligiblePackage]);

  const invalidatePendingAndPreview = () => {
    requestGenRef.current += 1;
    scopeGenRef.current += 1;
    previewAbortRef.current?.abort();
    scopeAbortRef.current?.abort();
    pdfAbortRef.current?.abort();
    isPreviewPendingRef.current = false;
    isPdfPendingRef.current = false;
    setIsGeneratingPreview(false);
    setIsUpdatingScope(false);
    setIsDownloadingPdf(false);
    setPreview(null);
    setQuantityInputs({});
    setQuantityError("");
    setRequestError("");
    setPdfError("");
  };

  const handleChange = (key, setter) => (e) => {
    setter(e.target.value);
    invalidatePendingAndPreview();
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const handleServiceChange = (e) => {
    const nextServiceId = e.target.value;
    const nextService = services.find((item) => item.id === nextServiceId);

    invalidatePendingAndPreview();
    setServiceId(nextServiceId);
    // Clear service-specific edits when changing services so copy and quantities don't carry over.
    setObjective(nextService ? nextService.defaultObjective : "");
    setTimelineText(nextService ? nextService.defaultTimelineText : "");
    setErrors((prev) => ({
      ...prev,
      serviceId: undefined,
      objective: undefined,
      timelineText: undefined,
    }));
  };

  const loadSample = () => {
    const sampleService =
      services.find((item) => item.id === SAMPLE.serviceId) || SAMPLE_SERVICE;
    invalidatePendingAndPreview();
    setClientName(SAMPLE.clientName);
    setServiceId(sampleService.id);
    setBudgetInr(SAMPLE.budgetInr);
    setPricingMode(SAMPLE.pricingMode);
    setObjective(sampleService.defaultObjective);
    setTimelineText(sampleService.defaultTimelineText);
    setValidUntil(sampleService.defaultValidUntil || getDefaultValidUntil());
    setErrors({});
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isPreviewPendingRef.current || isPdfPendingRef.current) {
      return;
    }

    const found = validateInputs(
      { clientName, serviceId, budgetInr, pricingMode, objective, timelineText, validUntil },
      services
    );
    setErrors(found);
    setRequestError("");
    setPdfError("");
    setQuantityError("");

    if (Object.keys(found).length > 0) {
      setPreview(null);
      setQuantityInputs({});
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
        body: JSON.stringify({
          clientName,
          serviceId,
          budgetInr,
          pricingMode,
          objective,
          timelineText,
          validUntil,
        }),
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
        setQuantityInputs({});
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
      setQuantityInputs(buildDraftInputs(data.lineItems));
      setQuantityError("");
    } catch (err) {
      if (err?.name === "AbortError" || requestGen !== requestGenRef.current) {
        return;
      }
      setPreview(null);
      setQuantityInputs({});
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

  const recalculateScopeOnServer = async (nextQuantitiesOrNull) => {
    if (!preview || !preview.hasEligiblePackage || isPreviewPendingRef.current) {
      return;
    }

    const requestGen = requestGenRef.current;
    scopeGenRef.current += 1;
    const scopeGen = scopeGenRef.current;
    scopeAbortRef.current?.abort();
    const controller = new AbortController();
    scopeAbortRef.current = controller;

    setIsUpdatingScope(true);
    setPdfError("");

    try {
      const response = await fetch("/api/proposals/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          clientName: preview.clientName,
          serviceId: preview.serviceId,
          budgetInr: preview.budgetInr,
          pricingMode: preview.pricingMode,
          objective: preview.objective,
          timelineText: preview.timelineText,
          validUntil: preview.validUntil,
          customQuantities: nextQuantitiesOrNull,
        }),
        signal: controller.signal,
      });

      if (
        requestGen !== requestGenRef.current ||
        scopeGen !== scopeGenRef.current
      ) {
        return;
      }

      if (!response.ok) {
        const errPayload = await readErrorPayload(
          response,
          "Could not recalculate quantities. Please check your values."
        );
        if (
          requestGen !== requestGenRef.current ||
          scopeGen !== scopeGenRef.current
        ) {
          return;
        }
        setQuantityError(
          errPayload.errors?.customQuantities || errPayload.detail
        );
        return;
      }

      const data = await response.json();
      if (
        requestGen !== requestGenRef.current ||
        scopeGen !== scopeGenRef.current
      ) {
        return;
      }

      setPreview(data);
      setQuantityError("");
      if (nextQuantitiesOrNull === null) {
        setQuantityInputs(buildDraftInputs(data.lineItems));
      }
    } catch (err) {
      if (
        err?.name === "AbortError" ||
        requestGen !== requestGenRef.current ||
        scopeGen !== scopeGenRef.current
      ) {
        return;
      }
      setQuantityError("Unable to recalculate scope right now. Please try again.");
    } finally {
      if (
        requestGen === requestGenRef.current &&
        scopeGen === scopeGenRef.current
      ) {
        setIsUpdatingScope(false);
      }
    }
  };

  const handleQuantityChange = (itemId, nextRawValue) => {
    if (!preview || !preview.hasEligiblePackage) return;

    const nextDrafts = {
      ...quantityInputs,
      [itemId]: nextRawValue,
    };
    setQuantityInputs(nextDrafts);
    setPdfError("");

    const check = validateWholeQuantities(preview.lineItems, nextDrafts);
    if (check.error) {
      scopeGenRef.current += 1;
      scopeAbortRef.current?.abort();
      setIsUpdatingScope(false);
      setQuantityError(check.error);
      return;
    }

    setQuantityError("");
    recalculateScopeOnServer(check.quantities);
  };

  const handleQuantityStep = (item, delta) => {
    const raw = String(quantityInputs[item.id] ?? item.quantity).trim();
    const base = /^\d+$/.test(raw) ? Number(raw) : item.quantity;
    const nextQty = Math.max(0, Math.min(1000, base + delta));
    handleQuantityChange(item.id, String(nextQty));
  };

  const handleResetToSuggested = () => {
    if (!preview || !preview.hasEligiblePackage) return;
    const defaults = {};
    for (const item of preview.lineItems) {
      defaults[item.id] = String(item.recommendedQuantity);
    }
    setQuantityInputs(defaults);
    setQuantityError("");
    recalculateScopeOnServer(null);
  };

  const handleDownloadPdf = async () => {
    if (
      !preview ||
      !preview.hasEligiblePackage ||
      quantityError ||
      isPreviewPendingRef.current ||
      isUpdatingScope ||
      isPdfPendingRef.current
    ) {
      return;
    }

    const activeQuantities = preview.isCustomized
      ? Object.fromEntries(preview.lineItems.map((item) => [item.id, item.quantity]))
      : null;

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
          objective: preview.objective,
          timelineText: preview.timelineText,
          validUntil: preview.validUntil,
          customQuantities: activeQuantities,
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
  const canDownloadPdf =
    Boolean(preview && preview.hasEligiblePackage) &&
    !quantityError &&
    !isUpdatingScope &&
    !isBusy;

  const hasDraftQtyChanges = Boolean(
    preview?.lineItems?.some(
      (item) =>
        String(quantityInputs[item.id] ?? item.quantity).trim() !==
        String(item.recommendedQuantity)
    )
  );
  const canResetScope = Boolean(
    preview &&
      preview.hasEligiblePackage &&
      (preview.isCustomized || hasDraftQtyChanges || quantityError) &&
      !isBusy
  );

  return (
    <div className="auraa-app">
      <header className="aa-header">
        <Wordmark />
        <div>
          <h1>Proposal Generator</h1>
          <p className="aa-sub">
            Prepare an agency proposal with curated demo packages, editable scope &amp; details, and A4 PDF export.
          </p>
        </div>
      </header>

      <main className="aa-grid">
        <section className="aa-panel" aria-labelledby="aa-details">
          <h2 id="aa-details">Client details</h2>
          <p className="aa-panel-lead">
            Load the sample or fill in details, generate a preview, adjust scope if needed, then download the PDF.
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
                onChange={handleServiceChange}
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

            <div className="aa-subsection">
              <h3 className="aa-subsection-title">Proposal details</h3>

              <div className="aa-field">
                <label htmlFor="aa-objective">Client objective</label>
                <textarea
                  id="aa-objective"
                  name="objective"
                  rows={3}
                  placeholder="Describe the client outcome for this engagement"
                  value={objective}
                  onChange={handleChange("objective", setObjective)}
                  aria-invalid={Boolean(errors.objective)}
                  aria-describedby={errors.objective ? "aa-objective-err" : undefined}
                />
                {errors.objective && (
                  <p id="aa-objective-err" className="aa-error" role="alert">
                    {errors.objective}
                  </p>
                )}
              </div>

              <div className="aa-field">
                <label htmlFor="aa-timeline">Delivery timeline</label>
                <textarea
                  id="aa-timeline"
                  name="timelineText"
                  rows={4}
                  placeholder={"Week 1: Kickoff\nWeek 2: Delivery"}
                  value={timelineText}
                  onChange={handleChange("timelineText", setTimelineText)}
                  aria-invalid={Boolean(errors.timelineText)}
                  aria-describedby={
                    errors.timelineText ? "aa-timeline-err" : "aa-timeline-help"
                  }
                />
                <p id="aa-timeline-help" className="aa-field-help">
                  One milestone per line (e.g. <code>Week 1: Brand review</code>).
                </p>
                {errors.timelineText && (
                  <p id="aa-timeline-err" className="aa-error" role="alert">
                    {errors.timelineText}
                  </p>
                )}
              </div>

              <div className="aa-field">
                <label htmlFor="aa-valid-until">Quote valid until</label>
                <input
                  id="aa-valid-until"
                  name="validUntil"
                  type="date"
                  value={validUntil}
                  onChange={handleChange("validUntil", setValidUntil)}
                  aria-invalid={Boolean(errors.validUntil)}
                  aria-describedby={errors.validUntil ? "aa-valid-err" : undefined}
                />
                {errors.validUntil && (
                  <p id="aa-valid-err" className="aa-error" role="alert">
                    {errors.validUntil}
                  </p>
                )}
              </div>
            </div>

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
                    : "Generate a valid preview to enable PDF download"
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

            {preview && preview.hasEligiblePackage && quantityError && (
              <p className="aa-hint">
                Fix the quantity error in the preview to enable PDF download.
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
                <strong>Generate preview</strong>, adjust quantities if needed, and
                then choose <strong>Download PDF</strong>.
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
                  <dd>
                    {preview.selectedTierName}
                    {preview.isCustomized ? " (Custom scope)" : ""}
                  </dd>
                </div>
                <div>
                  <dt>Client budget</dt>
                  <dd>{preview.budgetFormatted}</dd>
                </div>
                <div>
                  <dt>Quote valid until</dt>
                  <dd>{preview.validUntilFormatted}</dd>
                </div>
              </dl>

              {preview.selectedTierSummary && (
                <p className="aa-tier-summary">
                  <strong>{preview.selectedTierName} package:</strong>{" "}
                  {preview.selectedTierSummary}
                </p>
              )}

              {preview.isCustomized ? (
                <p className="aa-tier-note">
                  <strong>Customized scope:</strong> Quantities were adjusted from the{" "}
                  {preview.selectedTierName} recommendation. Rates remain fixed on the
                  server.
                </p>
              ) : (
                preview.reductionSummary && (
                  <p className="aa-tier-note">
                    <strong>Recommended fit vs. Standard:</strong>{" "}
                    {preview.reductionSummary} compared with Standard. (Internal
                    comparison is omitted from the client-facing PDF.)
                  </p>
                )
              )}

              <h3>Objective</h3>
              <p>{preview.objective}</p>

              <h3>Scope &amp; deliverables</h3>
              <ul className="aa-scope-list">
                {preview.deliverables.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>

              <h3>Delivery timeline ({preview.durationLabel})</h3>
              <ol className="aa-timeline">
                {preview.timeline.map((step, idx) => (
                  <li key={`${step.when}-${idx}`}>
                    <strong>{step.when}</strong>
                    <span>{step.what}</span>
                  </li>
                ))}
              </ol>

              <div className="aa-pricing-head">
                <h3>Pricing (demo rates)</h3>
                <button
                  type="button"
                  className="aa-btn-link"
                  onClick={handleResetToSuggested}
                  disabled={!canResetScope}
                >
                  Reset to suggested package
                </button>
              </div>
              <p className="aa-scope-edit-hint">
                Adjust whole-number deliverable quantities below to update the quote immediately.
              </p>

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
                      <tr key={item.id}>
                        <td>{item.label}</td>
                        <td className="num">
                          <div className="aa-qty-control">
                            <button
                              type="button"
                              className="aa-qty-step"
                              aria-label={`Decrease ${item.label} quantity`}
                              onClick={() => handleQuantityStep(item, -1)}
                              disabled={isBusy}
                            >
                              −
                            </button>
                            <input
                              type="text"
                              inputMode="numeric"
                              className="aa-qty-input"
                              aria-label={`${item.label} quantity`}
                              value={quantityInputs[item.id] ?? String(item.quantity)}
                              onChange={(e) =>
                                handleQuantityChange(item.id, e.target.value)
                              }
                              aria-invalid={Boolean(quantityError)}
                            />
                            <button
                              type="button"
                              className="aa-qty-step"
                              aria-label={`Increase ${item.label} quantity`}
                              onClick={() => handleQuantityStep(item, 1)}
                              disabled={isBusy}
                            >
                              +
                            </button>
                          </div>
                        </td>
                        <td className="num">{item.unitPriceFormatted}</td>
                        <td className="num">{item.amountFormatted}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th scope="row" colSpan={3}>
                        Total quote {isUpdatingScope ? "(updating…)" : ""}
                      </th>
                      <td className="num">{preview.totalFormatted}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>

              {quantityError && (
                <p className="aa-error" role="alert">
                  {quantityError}
                </p>
              )}

              <p className="aa-demo-note">
                {preview.demoRatesNote || "Demo rates applied from server catalogue."}
              </p>

              {preview.isOverBudget ? (
                <p className="aa-warn" role="alert">
                  {preview.isCustomized && preview.pricingMode === "fit_to_budget" ? (
                    <>
                      <strong>Customized scope exceeds budget:</strong> This{" "}
                      {preview.selectedTierName} quote is{" "}
                      {preview.overBudgetFormatted} over the client's budget of{" "}
                      {preview.budgetFormatted}. Package selection stays on{" "}
                      {preview.selectedTierName} rather than switching automatically.
                      (Not shown in the client-facing PDF.)
                    </>
                  ) : (
                    <>
                      This quote is {preview.overBudgetFormatted} over the client's
                      budget of {preview.budgetFormatted}. The quote is based on the
                      demo service rates, not the budget. (Not shown in the
                      client-facing PDF.)
                    </>
                  )}
                </p>
              ) : (
                <p className="aa-ok">
                  This quote is within the client's budget of {preview.budgetFormatted} (
                  <strong>{preview.budgetRemainingFormatted} remaining</strong>). (Budget
                  comparison is not shown in the client-facing PDF.)
                </p>
              )}

              <h3>Next steps</h3>
              <ol className="aa-next-steps">
                {preview.nextSteps.map((stepText) => (
                  <li key={stepText}>{stepText}</li>
                ))}
              </ol>
            </article>
          )}
        </section>
      </main>
    </div>
  );
}
