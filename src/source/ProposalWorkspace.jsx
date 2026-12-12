import { useEffect, useRef, useState } from "react";
import { apiJson } from "./api.js";
import { SparkleDocIcon } from "./Icons.jsx";

export const PRICING_MODES = [
  {
    id: "standard",
    label: "Standard package",
    hint: "Fixed scope and price at every budget.",
  },
  {
    id: "fit_to_budget",
    label: "Fit to budget",
    hint: "Highest package your budget covers.",
  },
];

export function getDefaultValidUntil() {
  const date = new Date();
  date.setDate(date.getDate() + 14);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function validateProposalInputs(
  { clientName, serviceId, budgetInr, pricingMode, objective, timelineText, validUntil },
  services
) {
  const errors = {};
  if (!String(clientName ?? "").trim()) {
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

  if (!String(objective ?? "").trim()) {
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

export function Wordmark() {
  return (
    <div className="aa-wordmark" aria-label="Auraa wordmark">
      <span className="aa-wordmark-name">Auraa<span aria-hidden="true">.</span></span>
      <span className="aa-wordmark-tag">MEDIA</span>
    </div>
  );
}

/**
 * Reusable side-by-side proposal editor & live preview workspace.
 * Supports client draft/estimate creation as well as admin review edits & approval.
 */
export default function ProposalWorkspace({
  services,
  initialProposal,
  defaultClientName = "",
  readOnly = false,
  isAdminMode = false,
  extraFormContent = null,
  actionButtons,
  onFormPayloadChange,
  onPreviewStateChange,
}) {
  const [clientName, setClientName] = useState(
    initialProposal?.clientName ?? defaultClientName
  );
  const [serviceId, setServiceId] = useState(initialProposal?.serviceId ?? "");
  const [budgetInr, setBudgetInr] = useState(
    initialProposal?.budgetInr != null ? String(initialProposal.budgetInr) : ""
  );
  const [pricingMode, setPricingMode] = useState(
    initialProposal?.pricingMode ?? "fit_to_budget"
  );
  const [objective, setObjective] = useState(initialProposal?.objective ?? "");
  const [timelineText, setTimelineText] = useState(
    initialProposal?.timelineText ?? ""
  );
  const [validUntil, setValidUntil] = useState(
    initialProposal?.validUntil ?? getDefaultValidUntil()
  );

  const [errors, setErrors] = useState({});
  const [preview, setPreview] = useState(initialProposal?.quote ?? null);
  const [quantityInputs, setQuantityInputs] = useState(() =>
    buildDraftInputs(initialProposal?.quote?.lineItems)
  );
  const [quantityError, setQuantityError] = useState("");
  const [requestError, setRequestError] = useState("");
  const [isGeneratingPreview, setIsGeneratingPreview] = useState(false);
  const [isUpdatingScope, setIsUpdatingScope] = useState(false);

  const previewRef = useRef(null);
  const requestGenRef = useRef(0);
  const scopeGenRef = useRef(0);
  const previewAbortRef = useRef(null);
  const scopeAbortRef = useRef(null);

  // Sync state when switching between selected proposals.
  useEffect(() => {
    requestGenRef.current += 1;
    scopeGenRef.current += 1;
    previewAbortRef.current?.abort();
    scopeAbortRef.current?.abort();

    setClientName(initialProposal?.clientName ?? defaultClientName);
    setServiceId(initialProposal?.serviceId ?? "");
    setBudgetInr(
      initialProposal?.budgetInr != null ? String(initialProposal.budgetInr) : ""
    );
    setPricingMode(initialProposal?.pricingMode ?? "fit_to_budget");
    setObjective(initialProposal?.objective ?? "");
    setTimelineText(initialProposal?.timelineText ?? "");
    setValidUntil(initialProposal?.validUntil ?? getDefaultValidUntil());
    setErrors({});
    setPreview(initialProposal?.quote ?? null);
    setQuantityInputs(buildDraftInputs(initialProposal?.quote?.lineItems));
    setQuantityError("");
    setRequestError("");
    setIsGeneratingPreview(false);
    setIsUpdatingScope(false);
  }, [initialProposal?.id, initialProposal?.updatedAt, initialProposal?.status, defaultClientName]);

  useEffect(() => {
    return () => {
      previewAbortRef.current?.abort();
      scopeAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    const activeQuantities =
      preview && preview.hasEligiblePackage !== false && preview.isCustomized
        ? Object.fromEntries(
            (preview.lineItems || []).map((item) => [item.id, item.quantity])
          )
        : null;

    onFormPayloadChange?.({
      clientName,
      serviceId,
      budgetInr,
      pricingMode,
      objective,
      timelineText,
      validUntil,
      customQuantities: activeQuantities,
    });
  }, [
    clientName,
    serviceId,
    budgetInr,
    pricingMode,
    objective,
    timelineText,
    validUntil,
    preview,
  ]);

  useEffect(() => {
    onPreviewStateChange?.({
      preview,
      quantityError,
      isGeneratingPreview,
      isUpdatingScope,
    });
  }, [preview, quantityError, isGeneratingPreview, isUpdatingScope]);

  const invalidatePendingAndPreview = () => {
    requestGenRef.current += 1;
    scopeGenRef.current += 1;
    previewAbortRef.current?.abort();
    scopeAbortRef.current?.abort();
    setIsGeneratingPreview(false);
    setIsUpdatingScope(false);
    setPreview(null);
    setQuantityInputs({});
    setQuantityError("");
    setRequestError("");
  };

  const handleChange = (key, setter) => (e) => {
    if (readOnly) return;
    setter(e.target.value);
    invalidatePendingAndPreview();
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const handleServiceChange = (e) => {
    if (readOnly) return;
    const nextServiceId = e.target.value;
    const nextService = services.find((item) => item.id === nextServiceId);

    invalidatePendingAndPreview();
    setServiceId(nextServiceId);
    setObjective(nextService ? nextService.defaultObjective : "");
    setTimelineText(nextService ? nextService.defaultTimelineText : "");
    setErrors((prev) => ({
      ...prev,
      serviceId: undefined,
      objective: undefined,
      timelineText: undefined,
    }));
  };

  const hasDemoService = services.some((s) => s.isDemo);

  const loadSample = () => {
    if (readOnly || !hasDemoService) return;
    const sampleService =
      services.find((item) => item.id === "social-media-management") ||
      services.find((item) => item.isDemo);
    if (!sampleService) return;

    invalidatePendingAndPreview();
    setClientName("Demo Café");
    setServiceId(sampleService.id);
    setBudgetInr("15000");
    setPricingMode("fit_to_budget");
    setObjective(sampleService.defaultObjective);
    setTimelineText(sampleService.defaultTimelineText);
    setValidUntil(sampleService.defaultValidUntil || getDefaultValidUntil());
    setErrors({});
  };

  const handleGeneratePreview = async (e) => {
    e?.preventDefault?.();
    if (readOnly || isGeneratingPreview) return;

    const found = validateProposalInputs(
      { clientName, serviceId, budgetInr, pricingMode, objective, timelineText, validUntil },
      services
    );
    setErrors(found);
    setRequestError("");
    setQuantityError("");

    if (Object.keys(found).length > 0) {
      setPreview(null);
      setQuantityInputs({});
      return;
    }

    const requestGen = requestGenRef.current;
    const controller = new AbortController();
    previewAbortRef.current = controller;
    setIsGeneratingPreview(true);

    try {
      const data = await apiJson("/api/proposals/preview", {
        method: "POST",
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
      if (err?.errors && Object.keys(err.errors).length > 0) {
        setErrors(err.errors);
      } else {
        setRequestError(
          err?.message || "Could not generate estimate preview. Please try again."
        );
      }
    } finally {
      if (requestGen === requestGenRef.current) {
        setIsGeneratingPreview(false);
      }
    }
  };

  const recalculateScopeOnServer = async (nextQuantitiesOrNull) => {
    if (
      readOnly ||
      !preview ||
      preview.hasEligiblePackage === false ||
      isGeneratingPreview
    ) {
      return;
    }

    const requestGen = requestGenRef.current;
    scopeGenRef.current += 1;
    const scopeGen = scopeGenRef.current;
    scopeAbortRef.current?.abort();
    const controller = new AbortController();
    scopeAbortRef.current = controller;

    setIsUpdatingScope(true);

    try {
      const data = await apiJson("/api/proposals/preview", {
        method: "POST",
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
      setQuantityError(
        err?.errors?.customQuantities ||
          err?.message ||
          "Could not recalculate quantities."
      );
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
    if (readOnly || !preview || preview.hasEligiblePackage === false) return;

    const nextDrafts = { ...quantityInputs, [itemId]: nextRawValue };
    setQuantityInputs(nextDrafts);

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
    if (readOnly) return;
    const raw = String(quantityInputs[item.id] ?? item.quantity).trim();
    const base = /^\d+$/.test(raw) ? Number(raw) : item.quantity;
    const nextQty = Math.max(0, Math.min(1000, base + delta));
    handleQuantityChange(item.id, String(nextQty));
  };

  const handleResetToSuggested = () => {
    if (readOnly || !preview || preview.hasEligiblePackage === false) return;
    const defaults = {};
    for (const item of preview.lineItems) {
      defaults[item.id] = String(item.recommendedQuantity ?? item.quantity);
    }
    setQuantityInputs(defaults);
    setQuantityError("");
    recalculateScopeOnServer(null);
  };

  const isApprovedView = initialProposal?.status === "approved";
  const hasDraftQtyChanges = Boolean(
    preview?.lineItems?.some(
      (item) =>
        String(quantityInputs[item.id] ?? item.quantity).trim() !==
        String(item.recommendedQuantity ?? item.quantity)
    )
  );
  const canResetScope = Boolean(
    !readOnly &&
      preview &&
      preview.hasEligiblePackage !== false &&
      (preview.isCustomized || hasDraftQtyChanges || quantityError) &&
      !isGeneratingPreview
  );

  return (
    <main className="aa-grid">
      <section className="aa-panel" aria-labelledby="aa-details">
        <h2 id="aa-details">
          {isAdminMode ? "Proposal brief & quote controls" : "Project brief"}
        </h2>
        <p className="aa-panel-lead">
          {readOnly
            ? "This proposal is locked and cannot be edited."
            : "Fill in details, choose a package mode, and generate a live estimate."}
        </p>

        {services.length === 0 ? (
          <p className="aa-warn" role="alert">
            No active services or rates are configured yet.
            {isAdminMode
              ? " Configure a service in the Service & Rate Catalogue tab."
              : " Please ask an administrator to configure service rates."}
          </p>
        ) : null}

        <form onSubmit={handleGeneratePreview} noValidate aria-busy={isGeneratingPreview}>
          <div className="aa-field">
            <label htmlFor="aa-client">Client / business name</label>
            <input
              id="aa-client"
              name="clientName"
              type="text"
              placeholder="e.g. Demo Café"
              value={clientName}
              onChange={handleChange("clientName", setClientName)}
              disabled={readOnly}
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
              disabled={readOnly}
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
                disabled={readOnly}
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

          <fieldset className="aa-field aa-mode-fieldset" disabled={readOnly}>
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
                    disabled={readOnly}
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
                disabled={readOnly}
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
                disabled={readOnly}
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
                disabled={readOnly}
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

          {extraFormContent}

          {!readOnly && (
            <div className="aa-actions">
              {hasDemoService && !isAdminMode && (
                <button
                  type="button"
                  className="aa-btn aa-btn-ghost"
                  onClick={loadSample}
                  disabled={isGeneratingPreview}
                >
                  Load sample
                </button>
              )}
              <button
                type="submit"
                className={preview || isAdminMode ? "aa-btn aa-btn-ghost" : "aa-btn aa-btn-primary"}
                disabled={isGeneratingPreview || services.length === 0}
              >
                {isGeneratingPreview ? "Generating estimate..." : "Generate preview"}
              </button>
            </div>
          )}

          {actionButtons}

          {requestError && (
            <p className="aa-banner-error" role="alert">
              {requestError}
            </p>
          )}
        </form>
      </section>

      <section className="aa-preview-col" aria-live="polite" ref={previewRef}>
        {isGeneratingPreview ? (
          <div className="aa-empty aa-empty-loading" role="status">
            <div className="aa-empty-icon-wrap aa-pulse" aria-hidden="true">
              <SparkleDocIcon />
            </div>
            <p className="aa-empty-title">Generating proposal estimate…</p>
            <p className="aa-muted">
              Calculating package selection and server-side unit rates.
            </p>
          </div>
        ) : !preview ? (
          <div className="aa-empty">
            <div className="aa-empty-icon-wrap" aria-hidden="true">
              <SparkleDocIcon />
            </div>
            <p className="aa-empty-title">No proposal preview yet</p>
            <p className="aa-muted">
              Fill in the proposal details and select{" "}
              <strong>Generate preview</strong> to view the itemized{" "}
              {isApprovedView ? "quote" : "estimate"}.
            </p>
          </div>
        ) : preview.hasEligiblePackage === false ? (
          <article className="aa-doc aa-ineligible" aria-label="No eligible package">
            <div className="aa-doc-top">
              <div className="aa-doc-brand">
                <Wordmark />
                <div className="aa-doc-title">
                  <h2>No eligible package</h2>
                  <p className="aa-muted">Prepared for {preview.clientName}</p>
                </div>
              </div>
              <span className="aa-estimate-badge">Estimate only</span>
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
                No curated package fits a budget of{" "}
                <strong>{preview.budgetFormatted}</strong>.
              </p>
              <p className="aa-ineligible-detail">
                The minimum package is <strong>{preview.minimumTierName}</strong> at{" "}
                <strong>{preview.minimumPackageFormatted}</strong> — this budget is{" "}
                <strong>{preview.shortfallFormatted} short</strong>. Increase the
                budget to at least {preview.minimumPackageFormatted}, or switch to{" "}
                <strong>Standard package</strong>.
              </p>
            </div>
          </article>
        ) : (
          <article className="aa-doc" aria-label="Proposal preview">
            <div className="aa-doc-top">
              <div className="aa-doc-brand">
                <Wordmark />
                <div className="aa-doc-title">
                  <h2>{isApprovedView ? "Approved Proposal" : "Proposal Estimate"}</h2>
                  <p className="aa-muted">Prepared for {preview.clientName}</p>
                </div>
              </div>
              <div className="aa-badge-row">
                {!isApprovedView ? (
                  <span className="aa-estimate-badge">Unapproved estimate</span>
                ) : (
                  <span className="aa-approved-badge">Approved final quote</span>
                )}
                {preview.isSample && (
                  <span className="aa-sample-badge">Sample proposal</span>
                )}
              </div>
            </div>

            <div className="aa-quote-value">
              <span>{isApprovedView ? "Approved total" : "Estimated total"}</span>
              <strong>{preview.totalFormatted}</strong>
              {!isApprovedView && <small>{preview.overBudgetInr > 0
                ? `${preview.overBudgetFormatted} over budget`
                : `${preview.budgetRemainingFormatted} left in budget`}</small>}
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
              {!isApprovedView && preview.budgetFormatted && (
                <div>
                  <dt>Client budget</dt>
                  <dd>{preview.budgetFormatted}</dd>
                </div>
              )}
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
                {preview.selectedTierName} package. Unit rates stay fixed on the server.
              </p>
            ) : (
              preview.reductionSummary && (
                <p className="aa-tier-note">
                  <strong>Recommended fit vs. Standard:</strong>{" "}
                  {preview.reductionSummary} compared with Standard.
                </p>
              )
            )}

            <h3>Objective</h3>
            <p>{preview.objective}</p>

            <h3>Scope &amp; deliverables</h3>
            <ul className="aa-scope-list">
              {(preview.deliverables || []).map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>

            <h3>Delivery timeline ({preview.durationLabel})</h3>
            <ol className="aa-timeline">
              {(preview.timeline || []).map((step, idx) => (
                <li key={`${step.when}-${idx}`}>
                  <strong>{step.when}</strong>
                  <span>{step.what}</span>
                </li>
              ))}
            </ol>

            <div className="aa-pricing-head">
              <h3>
                {isApprovedView ? "Approved pricing" : "Itemized estimate"}
                {preview.isDemoRates ? " (demo rates)" : ""}
              </h3>
              {!readOnly && (
                <button
                  type="button"
                  className="aa-btn-link"
                  onClick={handleResetToSuggested}
                  disabled={!canResetScope}
                >
                  Reset to suggested package
                </button>
              )}
            </div>
            {!readOnly && (
              <p className="aa-scope-edit-hint">
                Adjust whole-number quantities below to recalculate the estimate on the server.
              </p>
            )}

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
                  {(preview.lineItems || []).map((item) => (
                    <tr key={item.id}>
                      <td>{item.label}</td>
                      <td className="num">
                        {readOnly ? (
                          item.quantity
                        ) : (
                          <div className="aa-qty-control">
                            <button
                              type="button"
                              className="aa-qty-step"
                              aria-label={`Decrease ${item.label} quantity`}
                              onClick={() => handleQuantityStep(item, -1)}
                              disabled={isGeneratingPreview}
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
                              disabled={isGeneratingPreview}
                            >
                              +
                            </button>
                          </div>
                        )}
                      </td>
                      <td className="num">{item.unitPriceFormatted}</td>
                      <td className="num">{item.amountFormatted}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <th scope="row" colSpan={3}>
                      {isApprovedView ? "Approved total" : "Estimated total"}{" "}
                      {isUpdatingScope ? "(updating…)" : ""}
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

            {(preview.demoRatesNote || preview.ratesNote) && (
              <p className="aa-demo-note">
                {preview.demoRatesNote || preview.ratesNote}
              </p>
            )}

            {!isApprovedView && preview.budgetFormatted && (
              preview.isOverBudget ? (
                <p className="aa-warn" role="alert">
                  {preview.isCustomized && preview.pricingMode === "fit_to_budget" ? (
                    <>
                      <strong>Customized scope exceeds budget:</strong> This{" "}
                      {preview.selectedTierName} estimate is{" "}
                      {preview.overBudgetFormatted} over the budget of{" "}
                      {preview.budgetFormatted}. Package stays on{" "}
                      {preview.selectedTierName}.
                    </>
                  ) : (
                    <>
                      This estimate is {preview.overBudgetFormatted} over the budget
                      of {preview.budgetFormatted}.
                    </>
                  )}
                </p>
              ) : (
                <p className="aa-ok">
                  This estimate is within the budget of {preview.budgetFormatted} (
                  <strong>{preview.budgetRemainingFormatted} remaining</strong>).
                </p>
              )
            )}

            {isApprovedView && preview.approvedByName && (
              <p className="aa-ok">
                Approved by <strong>{preview.approvedByName}</strong>. Final PDF uses
                this immutable quote snapshot.
              </p>
            )}

            <h3>Next steps</h3>
            <ol className="aa-next-steps">
              {(preview.nextSteps || []).map((stepText) => (
                <li key={stepText}>{stepText}</li>
              ))}
            </ol>
          </article>
        )}
      </section>
    </main>
  );
}

