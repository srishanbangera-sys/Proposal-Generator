import { useEffect, useRef, useState } from "react";
import { apiJson, downloadProtectedPdf } from "./api.js";
import { DownloadIcon } from "./Icons.jsx";
import ProposalWorkspace from "./ProposalWorkspace.jsx";
import StatusProgress from "./StatusProgress.jsx";

const STATUS_LABELS = {
  draft: "Draft",
  in_review: "In review",
  changes_requested: "Changes requested",
  approved: "Approved",
};

function emptyServiceDraft() {
  return {
    isNew: true,
    id: "",
    name: "",
    durationLabel: "two weeks",
    demoRatesNote: "",
    defaultObjective: "",
    deliverablesText: "Discovery and strategy\nCore deliverables listed below",
    defaultTimelineText: "Week 1: Kickoff and outline\nWeek 2: Delivery and handoff",
    standardTierId: "standard",
    isDemo: false,
    isActive: true,
    rateItems: [
      {
        key: "deliverable_unit",
        label: "Primary deliverable",
        unitSingular: "unit",
        unitPlural: "units",
        unitPriceInr: 2500,
      },
    ],
    tiers: [
      {
        key: "starter",
        name: "Starter",
        summary: "Entry package",
        quantities: { deliverable_unit: 2 },
      },
      {
        key: "growth",
        name: "Growth",
        summary: "Balanced package",
        quantities: { deliverable_unit: 4 },
      },
      {
        key: "standard",
        name: "Standard",
        summary: "Full package",
        quantities: { deliverable_unit: 6 },
      },
    ],
  };
}

function serviceToDraft(service) {
  return {
    isNew: false,
    id: service.id,
    name: service.name,
    durationLabel: service.durationLabel,
    demoRatesNote: service.demoRatesNote || "",
    defaultObjective: service.defaultObjective,
    deliverablesText: (service.deliverables || []).join("\n"),
    defaultTimelineText: service.defaultTimelineText,
    standardTierId: service.standardTierId || "standard",
    isDemo: Boolean(service.isDemo),
    isActive: Boolean(service.isActive),
    rateItems: (service.rateItems || []).map((item) => ({
      key: item.key,
      label: item.label,
      unitSingular: item.unitSingular,
      unitPlural: item.unitPlural,
      unitPriceInr: item.unitPriceInr,
    })),
    tiers: (service.tiers || []).map((tier) => ({
      key: tier.key,
      name: tier.name,
      summary: tier.summary,
      quantities: { ...(tier.quantities || {}) },
    })),
  };
}

export default function AdminDashboard({ isProduction, onCatalogueChanged }) {
  const [tab, setTab] = useState("queue");

  // Review queue state
  const [statusFilter, setStatusFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [proposals, setProposals] = useState([]);
  const queueRequest = useRef(0);
  const detailRequest = useRef(0);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [queueError, setQueueError] = useState("");
  const [loadingQueue, setLoadingQueue] = useState(false);

  // Admin review workspace state
  const [adminServices, setAdminServices] = useState([]);
  const [formPayload, setFormPayload] = useState(null);
  const [previewState, setPreviewState] = useState({});
  const [clientFeedback, setClientFeedback] = useState("");
  const [internalNotes, setInternalNotes] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionNotice, setActionNotice] = useState("");
  const [submittingAction, setSubmittingAction] = useState(false);

  // Catalogue editor state
  const [catalogue, setCatalogue] = useState([]);
  const [serviceDraft, setServiceDraft] = useState(null);
  const [catalogueError, setCatalogueError] = useState("");
  const [catalogueNotice, setCatalogueNotice] = useState("");
  const [savingService, setSavingService] = useState(false);

  // Invites state
  const [invites, setInvites] = useState([]);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteName, setInviteName] = useState("");
  const [inviteBusiness, setInviteBusiness] = useState("");
  const [inviteRole, setInviteRole] = useState("client");
  const [inviteError, setInviteError] = useState("");
  const [createdInviteUrl, setCreatedInviteUrl] = useState("");
  const [creatingInvite, setCreatingInvite] = useState(false);

  const loadCatalogue = async () => {
    try {
      const items = await apiJson("/api/admin/catalogue");
      setCatalogue(items);
      setAdminServices(items);
      if (!serviceDraft && items.length > 0) {
        setServiceDraft(serviceToDraft(items[0]));
      }
    } catch (err) {
      setCatalogueError(err.message);
    }
  };

  const loadQueue = async () => {
    const request = ++queueRequest.current;
    setLoadingQueue(true);
    setQueueError("");
    try {
      const params = new URLSearchParams();
      if (statusFilter && statusFilter !== "all") params.set("status", statusFilter);
      if (searchQuery.trim()) params.set("q", searchQuery.trim());
      const queryStr = params.toString() ? `?${params.toString()}` : "";
      const list = await apiJson(`/api/admin/proposals${queryStr}`);
      if (request !== queueRequest.current) return;
      setProposals(list);
    } catch (err) {
      if (request === queueRequest.current) setQueueError(err.message);
    } finally {
      if (request === queueRequest.current) setLoadingQueue(false);
    }
  };

  const loadInvites = async () => {
    try {
      const list = await apiJson("/api/admin/invites");
      setInvites(list);
    } catch (err) {
      setInviteError(err.message);
    }
  };

  useEffect(() => {
    loadCatalogue();
    loadInvites();
  }, []);

  useEffect(() => {
    loadQueue();
  }, [statusFilter, searchQuery]);

  const handleSelectProposal = async (proposal) => {
    const request = ++detailRequest.current;
    setSelectedDetail(null);
    setActionError("");
    setActionNotice("");
    try {
      const detail = await apiJson(`/api/admin/proposals/${proposal.id}`);
      if (request !== detailRequest.current) return;
      setSelectedDetail(detail);
      setClientFeedback(detail.clientFeedback || "");
      setInternalNotes(detail.internalNotes || "");
    } catch (err) {
      if (request === detailRequest.current) setQueueError(err.message);
    }
  };

  const runAdminProposalAction = async (mode) => {
    if (!selectedDetail || submittingAction) return;
    if (previewState.quantityError) {
      setActionError(previewState.quantityError);
      return;
    }

    setSubmittingAction(true);
    setActionError("");
    setActionNotice("");

    try {
      let updated;
      if (mode === "save") {
        updated = await apiJson(`/api/admin/proposals/${selectedDetail.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            ...(formPayload || {}),
            clientFeedback,
            internalNotes,
          }),
        });
        setActionNotice("Saved review changes.");
      } else if (mode === "request_changes") {
        if (!clientFeedback.trim()) {
          setActionError("Enter client-facing feedback explaining the requested changes.");
          setSubmittingAction(false);
          return;
        }
        // Save any scope edits first, then mark changes requested.
        await apiJson(`/api/admin/proposals/${selectedDetail.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            ...(formPayload || {}),
            clientFeedback,
            internalNotes,
          }),
        });
        updated = await apiJson(
          `/api/admin/proposals/${selectedDetail.id}/request-changes`,
          {
            method: "POST",
            body: JSON.stringify({
              clientFeedback,
              internalNotes,
            }),
          }
        );
        setActionNotice("Returned to client with change request.");
      } else if (mode === "approve") {
        updated = await apiJson(`/api/admin/proposals/${selectedDetail.id}/approve`, {
          method: "POST",
          body: JSON.stringify({
            ...(formPayload || {}),
            clientFeedback,
            internalNotes,
          }),
        });
        setActionNotice(
          "Proposal approved. Immutable quote snapshot saved for official PDF export."
        );
      }

      if (updated) {
        setSelectedDetail(updated);
        setClientFeedback(updated.clientFeedback || "");
        setInternalNotes(updated.internalNotes || "");
        await loadQueue();
      }
    } catch (err) {
      setActionError(err.message);
    } finally {
      setSubmittingAction(false);
    }
  };

  const handleDownloadApprovedPdf = async () => {
    if (!selectedDetail?.canDownloadPdf) return;
    setActionError("");
    try {
      await downloadProtectedPdf(`/api/proposals/${selectedDetail.id}/pdf`);
    } catch (err) {
      setActionError(err.message);
    }
  };

  const handleSaveService = async (e) => {
    e.preventDefault();
    if (!serviceDraft || savingService) return;
    setSavingService(true);
    setCatalogueError("");
    setCatalogueNotice("");

    const payload = {
      id: serviceDraft.id.trim().toLowerCase(),
      name: serviceDraft.name,
      durationLabel: serviceDraft.durationLabel,
      demoRatesNote: serviceDraft.demoRatesNote,
      defaultObjective: serviceDraft.defaultObjective,
      deliverables: serviceDraft.deliverablesText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean),
      defaultTimelineText: serviceDraft.defaultTimelineText,
      standardTierId: serviceDraft.standardTierId,
      isDemo: Boolean(serviceDraft.isDemo),
      isActive: Boolean(serviceDraft.isActive),
      rateItems: serviceDraft.rateItems.map((item) => ({
        ...item,
        unitPriceInr: Number(item.unitPriceInr),
      })),
      tiers: serviceDraft.tiers.map((tier) => ({
        ...tier,
        quantities: Object.fromEntries(
          Object.entries(tier.quantities).map(([k, v]) => [k, Number(v)])
        ),
      })),
    };

    try {
      const saved = serviceDraft.isNew
        ? await apiJson("/api/admin/catalogue/services", {
            method: "POST",
            body: JSON.stringify(payload),
          })
        : await apiJson(`/api/admin/catalogue/services/${serviceDraft.id}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          });

      setServiceDraft(serviceToDraft(saved));
      setCatalogueNotice(
        `Saved ${saved.name}. Already-approved proposal snapshots remain unchanged.`
      );
      await loadCatalogue();
      onCatalogueChanged?.();
    } catch (err) {
      setCatalogueError(err.message);
    } finally {
      setSavingService(false);
    }
  };

  const handleCreateInvite = async (e) => {
    e.preventDefault();
    if (creatingInvite) return;
    setCreatingInvite(true);
    setInviteError("");
    setCreatedInviteUrl("");

    try {
      const result = await apiJson("/api/admin/invites", {
        method: "POST",
        body: JSON.stringify({
          email: inviteEmail,
          fullName: inviteName,
          businessName: inviteBusiness || null,
          role: inviteRole,
        }),
      });
      setCreatedInviteUrl(
        result.invitePath
          ? `${window.location.origin}${result.invitePath}`
          : result.inviteUrl
      );
      setInviteEmail("");
      setInviteName("");
      setInviteBusiness("");
      await loadInvites();
    } catch (err) {
      setInviteError(err.message);
    } finally {
      setCreatingInvite(false);
    }
  };

  return (
    <div className="aa-portal-section">
      <nav className="aa-tabs" aria-label="Admin sections">
        <button
          type="button"
          className={`aa-tab${tab === "queue" ? " is-active" : ""}`}
          onClick={() => {
            setTab("queue");
            loadQueue();
          }}
        >
          Proposals ({proposals.length})
        </button>
        <button
          type="button"
          className={`aa-tab${tab === "catalogue" ? " is-active" : ""}`}
          onClick={() => setTab("catalogue")}
        >
          Service &amp; rate catalogue
        </button>
        <button
          type="button"
          className={`aa-tab${tab === "invites" ? " is-active" : ""}`}
          onClick={() => setTab("invites")}
        >
          Invite accounts
        </button>
      </nav>

      {tab === "queue" && (
        <div className="aa-queue-layout">
          <section className="aa-panel aa-queue-bar" aria-label="Review queue">
            <h2>Review queue</h2>
            <div className="aa-queue-filters">
              <div className="aa-filter-field">
                <label htmlFor="aa-admin-search">Search proposals</label>
                <input
                  id="aa-admin-search"
                  type="search"
                  placeholder="Client name, business, or email"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>
              <div className="aa-filter-field">
                <label htmlFor="aa-admin-status">Status</label>
                <select
                  id="aa-admin-status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="all">All statuses</option>
                  <option value="in_review">In review</option>
                  <option value="changes_requested">Changes requested</option>
                  <option value="draft">Draft</option>
                  <option value="approved">Approved</option>
                </select>
              </div>
              <div className="aa-filter-action">
                <button
                  type="button"
                  className="aa-btn aa-btn-ghost"
                  onClick={() => loadQueue()}
                  disabled={loadingQueue}
                >
                  {loadingQueue ? "Refreshing..." : "Refresh queue"}
                </button>
              </div>
            </div>

            {queueError && (
              <p className="aa-banner-error" role="alert">
                {queueError}
              </p>
            )}

            {loadingQueue ? (
              <p className="aa-muted">Loading queue…</p>
            ) : proposals.length === 0 ? (
              <p className="aa-muted">No matching proposals found.</p>
            ) : (
              <div className="aa-proposal-list">
                {proposals.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    disabled={submittingAction || previewState.isUpdatingScope || previewState.isGeneratingPreview}
                    className={`aa-proposal-row${
                      selectedDetail?.id === item.id ? " is-selected" : ""
                    }`}
                    onClick={() => handleSelectProposal(item)}
                  >
                    <div className="aa-row-main">
                      <strong>{item.clientName}</strong>
                      <span className="aa-row-sub">
                        {item.quote?.serviceName || item.serviceId}
                        {item.clientEmail ? ` • ${item.clientEmail}` : ""}
                      </span>
                    </div>
                    <div className="aa-row-meta">
                      <span className={`aa-status aa-status-${item.status}`}>
                        {STATUS_LABELS[item.status] || item.status}
                      </span>
                      <span className="aa-row-total">
                        {item.quote?.totalFormatted || item.budgetFormatted}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </section>

          {selectedDetail ? (
            <div className="aa-review-detail">
              <div className="aa-review-banner-wrap">
                <StatusProgress status={selectedDetail.status} />
                <div className="aa-review-banner">
                  <div>
                    <strong>{selectedDetail.clientName}</strong>
                    <span className="aa-muted">
                      {" "}
                      — {STATUS_LABELS[selectedDetail.status]}
                      {selectedDetail.approvedByName
                        ? ` (Approved by ${selectedDetail.approvedByName})`
                        : ""}
                    </span>
                  </div>
                  {selectedDetail.canDownloadPdf && (
                    <button
                      type="button"
                      className="aa-btn aa-btn-secondary"
                      onClick={handleDownloadApprovedPdf}
                    >
                      <DownloadIcon />
                      Download approved PDF
                    </button>
                  )}
                </div>
              </div>

              <ProposalWorkspace
                services={adminServices}
                initialProposal={selectedDetail}
                readOnly={selectedDetail.status === "approved"}
                isAdminMode={true}
                onFormPayloadChange={setFormPayload}
                onPreviewStateChange={setPreviewState}
                extraFormContent={
                  <div className="aa-subsection">
                    <h3 className="aa-subsection-title">Admin review notes</h3>
                    <div className="aa-field">
                      <div className="aa-label-badge-row">
                        <label htmlFor="aa-client-feedback">
                          Client feedback (visible to client)
                        </label>
                        <span className="aa-vis-tag aa-vis-client">Shown to client</span>
                      </div>
                      <textarea
                        id="aa-client-feedback"
                        rows={2}
                        placeholder="Optional message shown to the client on approval or change request"
                        value={clientFeedback}
                        onChange={(e) => setClientFeedback(e.target.value)}
                        disabled={selectedDetail.status === "approved"}
                      />
                    </div>
                    <div className="aa-field">
                      <div className="aa-label-badge-row">
                        <label htmlFor="aa-internal-notes">
                          Internal agency notes (never shown to client or PDF)
                        </label>
                        <span className="aa-vis-tag aa-vis-private">Agency only</span>
                      </div>
                      <textarea
                        id="aa-internal-notes"
                        rows={2}
                        placeholder="Internal team notes, margin thoughts, or follow-up reminders"
                        value={internalNotes}
                        onChange={(e) => setInternalNotes(e.target.value)}
                        disabled={selectedDetail.status === "approved"}
                      />
                    </div>
                  </div>
                }
                actionButtons={
                  <>
                    {selectedDetail.status !== "approved" && (
                      <div className="aa-actions">
                        <button
                          type="button"
                          className="aa-btn aa-btn-ghost"
                          disabled={submittingAction || previewState.isUpdatingScope || previewState.isGeneratingPreview}
                          onClick={() => runAdminProposalAction("save")}
                        >
                          Save review edits
                        </button>
                        <button
                          type="button"
                          className="aa-btn aa-btn-warn"
                          disabled={submittingAction || previewState.isUpdatingScope || previewState.isGeneratingPreview}
                          onClick={() => runAdminProposalAction("request_changes")}
                        >
                          Request changes
                        </button>
                        <button
                          type="button"
                          className="aa-btn aa-btn-primary"
                          disabled={submittingAction || previewState.isUpdatingScope || previewState.isGeneratingPreview}
                          onClick={() => runAdminProposalAction("approve")}
                        >
                          Approve &amp; lock final quote
                        </button>
                      </div>
                    )}
                    {actionError && (
                      <p className="aa-banner-error" role="alert">
                        {actionError}
                      </p>
                    )}
                    {actionNotice && (
                      <p className="aa-ok" role="status">
                        {actionNotice}
                      </p>
                    )}
                  </>
                }
              />
            </div>
          ) : (
            <div className="aa-empty">
              <p className="aa-empty-title">Select a proposal to review</p>
              <p className="aa-muted">
                Choose a proposal from the review queue above to inspect the brief,
                adjust deliverables, request changes, or lock an approved quote.
              </p>
            </div>
          )}
        </div>
      )}

      {tab === "catalogue" && (
        <div className="aa-grid">
          <section className="aa-panel">
            <h2>Services &amp; rates</h2>
            <p className="aa-panel-lead">
              Configure real service rates here. Updating rates affects future
              estimates only and never alters already-approved PDFs.
            </p>
            {isProduction && (
              <p className="aa-warn" role="status">
                Production mode blocks fictional demo services. Ensure active services
                have <strong>Demo service</strong> unchecked.
              </p>
            )}
            <div className="aa-actions">
              <button
                type="button"
                className="aa-btn aa-btn-primary"
                onClick={() => {
                  setServiceDraft(emptyServiceDraft());
                  setCatalogueError("");
                  setCatalogueNotice("");
                }}
              >
                + New service
              </button>
            </div>
            <div className="aa-proposal-list aa-mt">
              {catalogue.map((svc) => (
                <button
                  key={svc.id}
                  type="button"
                  className={`aa-proposal-row${
                    serviceDraft && !serviceDraft.isNew && serviceDraft.id === svc.id
                      ? " is-selected"
                      : ""
                  }`}
                  onClick={() => {
                    setServiceDraft(serviceToDraft(svc));
                    setCatalogueError("");
                    setCatalogueNotice("");
                  }}
                >
                  <div className="aa-row-main">
                    <strong>{svc.name}</strong>
                    <span className="aa-row-sub">
                      {svc.id} • {svc.durationLabel}
                    </span>
                  </div>
                  <div className="aa-row-meta">
                    <span className="aa-status">
                      {svc.isActive ? "Active" : "Inactive"}
                      {svc.isDemo ? " (Demo)" : ""}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </section>

          <section className="aa-panel">
            {serviceDraft ? (
              <form onSubmit={handleSaveService}>
                <h2>
                  {serviceDraft.isNew
                    ? "Create service"
                    : `Edit ${serviceDraft.name}`}
                </h2>

                {serviceDraft.isNew && (
                  <div className="aa-field">
                    <label htmlFor="aa-svc-id">Service ID (slug)</label>
                    <input
                      id="aa-svc-id"
                      type="text"
                      placeholder="e.g. brand-sprint"
                      value={serviceDraft.id}
                      onChange={(e) =>
                        setServiceDraft({ ...serviceDraft, id: e.target.value })
                      }
                      required
                    />
                  </div>
                )}

                <div className="aa-field">
                  <label htmlFor="aa-svc-name">Service name</label>
                  <input
                    id="aa-svc-name"
                    type="text"
                    value={serviceDraft.name}
                    onChange={(e) =>
                      setServiceDraft({ ...serviceDraft, name: e.target.value })
                    }
                    required
                  />
                </div>

                <div className="aa-field">
                  <label htmlFor="aa-svc-duration">Duration label</label>
                  <input
                    id="aa-svc-duration"
                    type="text"
                    value={serviceDraft.durationLabel}
                    onChange={(e) =>
                      setServiceDraft({
                        ...serviceDraft,
                        durationLabel: e.target.value,
                      })
                    }
                    required
                  />
                </div>

                <div className="aa-field">
                  <label htmlFor="aa-svc-note">Rates footnote</label>
                  <input
                    id="aa-svc-note"
                    type="text"
                    value={serviceDraft.demoRatesNote}
                    onChange={(e) =>
                      setServiceDraft({
                        ...serviceDraft,
                        demoRatesNote: e.target.value,
                      })
                    }
                  />
                </div>

                <div className="aa-field">
                  <label htmlFor="aa-svc-obj">Default objective</label>
                  <textarea
                    id="aa-svc-obj"
                    rows={2}
                    value={serviceDraft.defaultObjective}
                    onChange={(e) =>
                      setServiceDraft({
                        ...serviceDraft,
                        defaultObjective: e.target.value,
                      })
                    }
                    required
                  />
                </div>

                <div className="aa-field">
                  <label htmlFor="aa-svc-deliv">Deliverables (one per line)</label>
                  <textarea
                    id="aa-svc-deliv"
                    rows={3}
                    value={serviceDraft.deliverablesText}
                    onChange={(e) =>
                      setServiceDraft({
                        ...serviceDraft,
                        deliverablesText: e.target.value,
                      })
                    }
                    required
                  />
                </div>

                <div className="aa-field">
                  <label htmlFor="aa-svc-time">Default timeline (one step per line)</label>
                  <textarea
                    id="aa-svc-time"
                    rows={3}
                    value={serviceDraft.defaultTimelineText}
                    onChange={(e) =>
                      setServiceDraft({
                        ...serviceDraft,
                        defaultTimelineText: e.target.value,
                      })
                    }
                    required
                  />
                </div>

                <div className="aa-subsection">
                  <h3 className="aa-subsection-title">Unit rates (INR)</h3>
                  {serviceDraft.rateItems.map((item, idx) => (
                    <div key={item.key} className="aa-rate-row">
                      <span>
                        <strong>{item.label}</strong> (<code>{item.key}</code>)
                      </span>
                      <div className="aa-money aa-rate-input">
                        <span aria-hidden="true">₹</span>
                        <input
                          type="number"
                          min={1}
                          step={1}
                          aria-label={`Rate in INR for ${item.label}`}
                          value={item.unitPriceInr}
                          onChange={(e) => {
                            const nextRates = [...serviceDraft.rateItems];
                            nextRates[idx] = {
                              ...item,
                              unitPriceInr: e.target.value,
                            };
                            setServiceDraft({ ...serviceDraft, rateItems: nextRates });
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                <div className="aa-subsection">
                  <h3 className="aa-subsection-title">Package tier quantities</h3>
                  {serviceDraft.tiers.map((tier, tIdx) => (
                    <div key={tier.key} className="aa-tier-edit-box">
                      <strong>{tier.name}</strong>
                      <div className="aa-tier-qty-grid">
                        {serviceDraft.rateItems.map((item) => (
                          <label key={item.key} className="aa-tier-qty-item">
                            <span>{item.label}</span>
                            <input
                              type="number"
                              min={0}
                              step={1}
                              value={tier.quantities[item.key] ?? 0}
                              onChange={(e) => {
                                const nextTiers = [...serviceDraft.tiers];
                                nextTiers[tIdx] = {
                                  ...tier,
                                  quantities: {
                                    ...tier.quantities,
                                    [item.key]: e.target.value,
                                  },
                                };
                                setServiceDraft({ ...serviceDraft, tiers: nextTiers });
                              }}
                            />
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="aa-checkbox-row">
                  <label>
                    <input
                      type="checkbox"
                      checked={serviceDraft.isActive}
                      onChange={(e) =>
                        setServiceDraft({
                          ...serviceDraft,
                          isActive: e.target.checked,
                        })
                      }
                    />
                    Active for client requests
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={serviceDraft.isDemo}
                      onChange={(e) =>
                        setServiceDraft({
                          ...serviceDraft,
                          isDemo: e.target.checked,
                        })
                      }
                    />
                    Demo service (blocked in production)
                  </label>
                </div>

                <div className="aa-actions">
                  <button
                    type="submit"
                    className="aa-btn aa-btn-primary"
                    disabled={savingService}
                  >
                    {savingService ? "Saving service..." : "Save service & rates"}
                  </button>
                </div>

                {catalogueError && (
                  <p className="aa-banner-error" role="alert">
                    {catalogueError}
                  </p>
                )}
                {catalogueNotice && (
                  <p className="aa-ok" role="status">
                    {catalogueNotice}
                  </p>
                )}
              </form>
            ) : (
              <p className="aa-muted">Select or create a service to configure rates.</p>
            )}
          </section>
        </div>
      )}

      {tab === "invites" && (
        <div className="aa-grid">
          <section className="aa-panel">
            <h2>Create invite</h2>
            <p className="aa-panel-lead">
              Generate a one-time invite link to share manually. No automatic emails
              are sent.
            </p>
            <form onSubmit={handleCreateInvite}>
              <div className="aa-field">
                <label htmlFor="aa-inv-email">Email</label>
                <input
                  id="aa-inv-email"
                  type="email"
                  required
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                />
              </div>
              <div className="aa-field">
                <label htmlFor="aa-inv-name">Full name</label>
                <input
                  id="aa-inv-name"
                  type="text"
                  required
                  value={inviteName}
                  onChange={(e) => setInviteName(e.target.value)}
                />
              </div>
              <div className="aa-field">
                <label htmlFor="aa-inv-biz">Client / business name</label>
                <input
                  id="aa-inv-biz"
                  type="text"
                  placeholder="Optional for admins"
                  value={inviteBusiness}
                  onChange={(e) => setInviteBusiness(e.target.value)}
                />
              </div>
              <div className="aa-field">
                <label htmlFor="aa-inv-role">Role</label>
                <select
                  id="aa-inv-role"
                  value={inviteRole}
                  onChange={(e) => setInviteRole(e.target.value)}
                >
                  <option value="client">Client</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
              <div className="aa-actions">
                <button
                  type="submit"
                  className="aa-btn aa-btn-primary"
                  disabled={creatingInvite}
                >
                  {creatingInvite ? "Creating invite..." : "Generate invite link"}
                </button>
              </div>
              {inviteError && (
                <p className="aa-banner-error" role="alert">
                  {inviteError}
                </p>
              )}
              {createdInviteUrl && (
                <div className="aa-ok" role="status">
                  <strong>Invite link ready (copy and share privately):</strong>
                  <p className="aa-invite-url">{createdInviteUrl}</p>
                </div>
              )}
            </form>
          </section>

          <section className="aa-panel">
            <h2>Recent invites</h2>
            {invites.length === 0 ? (
              <p className="aa-muted">No invites created yet.</p>
            ) : (
              <div className="aa-table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Email</th>
                      <th scope="col">Role</th>
                      <th scope="col">Business</th>
                      <th scope="col">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {invites.map((inv) => (
                      <tr key={inv.id}>
                        <td>{inv.email}</td>
                        <td>{inv.role}</td>
                        <td>{inv.businessName || "—"}</td>
                        <td>{inv.acceptedAt ? "Accepted" : "Pending"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

