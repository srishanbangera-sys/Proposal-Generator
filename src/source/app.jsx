import { useEffect, useRef, useState } from "react";
import "./app.css";
import LandingPage from "./LandingPage.jsx";
import AdminDashboard from "./AdminDashboard.jsx";
import ProposalWorkspace, {
  Wordmark,
  validateProposalInputs,
} from "./ProposalWorkspace.jsx";
import StatusProgress from "./StatusProgress.jsx";
import { ArrowRightIcon, DownloadIcon, EyeIcon } from "./Icons.jsx";
import { useScrollMetrics, useScrollReveal } from "./motion.js";
import { apiJson, downloadProtectedPdf } from "./api.js";

function userInitials(fullName, email) {
  const source = (fullName || email || "U").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return source.slice(0, 2).toUpperCase();
}

const STATUS_LABELS = {
  draft: "Draft",
  in_review: "In review",
  changes_requested: "Changes requested",
  approved: "Approved",
};

function normalizePath(pathname) {
  if (!pathname || pathname === "/") return "/";
  return pathname.replace(/\/+$/, "") || "/";
}

function LoginPage({ onLoggedIn, onBackToLanding, notice }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [entry, setEntry] = useState("Customer");

  const authenticate = async (rawEmail, rawPassword) => {
    if (submitting) return;
    if (!rawEmail.trim() || !rawPassword) {
      setError("Enter your email address and password.");
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const formBody = new URLSearchParams();
      formBody.set("username", rawEmail.trim().toLowerCase());
      formBody.set("password", rawPassword);

      const response = await fetch("/api/auth/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: formBody,
      });

      if (!response.ok) {
        if (response.status === 400 || response.status === 401) {
          setError("Invalid email or password.");
        } else {
          setError("Unable to sign in right now. Please try again.");
        }
        return;
      }

      const me = await apiJson("/api/auth/me");
      onLoggedIn(me);
    } catch {
      setError("Unable to reach the authentication server.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    await authenticate(email, password);
  };

  return (
    <div className="auraa-app aa-auth-page">
      <header className="aa-header aa-masthead">
        <button
          type="button"
          className="aa-brand-home-btn"
          onClick={onBackToLanding}
          aria-label="Back to Auraa Media overview"
        >
          <Wordmark />
        </button>
        <div className="aa-masthead-right">
          <span>Proposal studio</span>
          <button
            type="button"
            className="aa-btn aa-btn-ghost aa-btn-sm"
            onClick={onBackToLanding}
          >
            Overview
          </button>
        </div>
      </header>
      <main className="aa-login-layout aa-enter-up">
        <section className="aa-cover">
          <div className="aa-cover-art" aria-hidden="true"><i /><i /><i /></div>
          <h1>Your proposal<br /><em>workspace.</em></h1>
          <p>Shape the brief, explore pricing and keep your approved proposal in one place.</p>
        </section>
        <section className="aa-panel aa-login-panel" aria-labelledby="aa-login-heading">
          <h2 id="aa-login-heading">Sign in</h2>
          <p className="aa-panel-lead">Use your invited Auraa Media account.</p>
          <div className="aa-entry" role="group" aria-label="Portal entry">
            {["Customer", "Admin"].map((label) => (
              <button key={label} type="button" aria-pressed={entry === label}
                onClick={() => setEntry(label)}>{label}</button>
            ))}
          </div>
          <p className="aa-muted">{entry === "Admin" ? "Review proposals and manage agency rates." : "Create a brief and track its review."}</p>
          {notice && <p className="aa-warn" role="status">{notice}</p>}
          <form onSubmit={handleSubmit} noValidate>
            <div className="aa-field">
              <label htmlFor="aa-login-email">Email</label>
              <input
                id="aa-login-email"
                name="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="aa-field">
              <label htmlFor="aa-login-password">Password</label>
              <div className="aa-password-wrap">
                <input
                  id="aa-login-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <button
                  type="button"
                  className="aa-password-toggle"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  <EyeIcon off={showPassword} />
                </button>
              </div>
            </div>

            <div className="aa-actions">
              <button
                type="submit"
                className="aa-btn aa-btn-primary aa-btn-pill"
                disabled={submitting}
              >
                {submitting ? "Signing in..." : "Sign in"}
                <ArrowRightIcon className="aa-btn-arrow" />
              </button>
            </div>

            {error && (
              <p className="aa-banner-error" role="alert">
                {error}
              </p>
            )}
          </form>

        </section>
      </main>
    </div>
  );
}

function AcceptInvitePage({ token, onDone }) {
  const [inviteInfo, setInviteInfo] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [fullName, setFullName] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [completed, setCompleted] = useState(false);

  useEffect(() => {
    if (!token) {
      setLoadError("Missing invite token.");
      return;
    }
    apiJson(`/api/auth/invites/${encodeURIComponent(token)}`)
      .then((data) => {
        setInviteInfo(data);
        setFullName(data.fullName || "");
        setBusinessName(data.businessName || "");
      })
      .catch((err) => {
        setLoadError(err.message || "Invalid or expired invite link.");
      });
  }, [token]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting) return;
    setSubmitError("");

    if (password.length < 10) {
      setSubmitError("Password must be at least 10 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setSubmitError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await apiJson("/api/auth/accept-invite", {
        method: "POST",
        body: JSON.stringify({
          token,
          password,
          fullName,
          businessName: businessName || null,
        }),
      });
      setCompleted(true);
    } catch (err) {
      setSubmitError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auraa-app">
      <header className="aa-header">
        <Wordmark />
        <div>
          <h1>Accept Invitation</h1>
          <p className="aa-sub">Set your password to activate your Auraa account.</p>
        </div>
      </header>

      <main className="aa-auth-wrap">
        <section className="aa-panel aa-auth-card">
          {loadError ? (
            <>
              <h2>Invitation unavailable</h2>
              <p className="aa-banner-error" role="alert">
                {loadError}
              </p>
              <div className="aa-actions">
                <button
                  type="button"
                  className="aa-btn aa-btn-primary"
                  onClick={onDone}
                >
                  Go to sign in
                </button>
              </div>
            </>
          ) : completed ? (
            <>
              <h2>Account activated</h2>
              <p className="aa-ok" role="status">
                Your password has been set for <strong>{inviteInfo?.email}</strong>.
              </p>
              <div className="aa-actions">
                <button
                  type="button"
                  className="aa-btn aa-btn-primary"
                  onClick={onDone}
                >
                  Continue to sign in
                </button>
              </div>
            </>
          ) : !inviteInfo ? (
            <p className="aa-muted">Verifying invitation…</p>
          ) : (
            <form onSubmit={handleSubmit} noValidate>
              <h2>Activate {inviteInfo.role} account</h2>
              <p className="aa-panel-lead">
                Invited email: <strong>{inviteInfo.email}</strong>
              </p>

              <div className="aa-field">
                <label htmlFor="aa-acc-name">Full name</label>
                <input
                  id="aa-acc-name"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>

              {inviteInfo.role === "client" && (
                <div className="aa-field">
                  <label htmlFor="aa-acc-biz">Business / client name</label>
                  <input
                    id="aa-acc-biz"
                    type="text"
                    value={businessName}
                    onChange={(e) => setBusinessName(e.target.value)}
                  />
                </div>
              )}

              <div className="aa-field">
                <label htmlFor="aa-acc-pass">Create password (min. 10 chars)</label>
                <input
                  id="aa-acc-pass"
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>

              <div className="aa-field">
                <label htmlFor="aa-acc-confirm">Confirm password</label>
                <input
                  id="aa-acc-confirm"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                />
              </div>

              <div className="aa-actions">
                <button
                  type="submit"
                  className="aa-btn aa-btn-primary"
                  disabled={submitting}
                >
                  {submitting ? "Activating..." : "Activate account"}
                </button>
              </div>

              {submitError && (
                <p className="aa-banner-error" role="alert">
                  {submitError}
                </p>
              )}
            </form>
          )}
        </section>
      </main>
    </div>
  );
}

function ClientDashboard({ user, services }) {
  const selectionRequest = useRef(0);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState("");
  const [proposals, setProposals] = useState([]);
  const [selectedProposal, setSelectedProposal] = useState(null);
  const [draftNonce, setDraftNonce] = useState(0);
  const [formPayload, setFormPayload] = useState(null);
  const [previewState, setPreviewState] = useState({});
  const [actionError, setActionError] = useState("");
  const [actionNotice, setActionNotice] = useState("");
  const [saving, setSaving] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const loadProposals = async (selectId = null) => {
    try {
      setLoadingList(true);
      setListError("");
      const list = await apiJson("/api/proposals");
      setProposals(list);
      const targetId = selectId || selectedProposal?.id;
      if (targetId) {
        const match = list.find((p) => p.id === targetId);
        if (match) setSelectedProposal(match);
      }
    } catch (err) {
      setListError(err.message);
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    loadProposals();
  }, []);

  const startNewProposal = () => {
    selectionRequest.current++;
    setSelectedProposal(null);
    setDraftNonce((n) => n + 1);
    setActionError("");
    setActionNotice("");
  };

  const handleSelectProposal = async (item) => {
    const request = ++selectionRequest.current;
    setActionError("");
    setActionNotice("");
    try {
      const fresh = await apiJson(`/api/proposals/${item.id}`);
      if (request === selectionRequest.current) setSelectedProposal(fresh);
    } catch (err) {
      setActionError(err.message);
    }
  };

  const canClientEdit =
    !selectedProposal ||
    selectedProposal.status === "draft" ||
    selectedProposal.status === "changes_requested";

  const saveDraftAndMaybeSubmit = async (shouldSubmit) => {
    if (saving || !canClientEdit) return;
    if (previewState.quantityError) {
      setActionError(previewState.quantityError);
      return;
    }

    const payload = formPayload || {};
    const validationErrors = validateProposalInputs(payload, services);
    if (Object.keys(validationErrors).length > 0) {
      setActionError(Object.values(validationErrors)[0]);
      return;
    }

    setSaving(true);
    setActionError("");
    setActionNotice("");

    try {
      let saved;
      if (!selectedProposal) {
        saved = await apiJson("/api/proposals", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      } else {
        saved = await apiJson(`/api/proposals/${selectedProposal.id}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
      }

      setSelectedProposal(saved);
      if (shouldSubmit) {
        const draft = saved;
        setProposals((previous) => [draft, ...previous.filter((item) => item.id !== draft.id)]);
        saved = await apiJson(`/api/proposals/${saved.id}/submit`, {
          method: "POST",
        });
        setActionNotice("Proposal submitted for agency review.");
      } else {
        setActionNotice("Draft saved.");
      }

      setSelectedProposal(saved);
      await loadProposals(saved.id);
    } catch (err) {
      setActionError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!selectedProposal?.canDownloadPdf || downloadingPdf) return;
    setDownloadingPdf(true);
    setActionError("");
    try {
      await downloadProtectedPdf(`/api/proposals/${selectedProposal.id}/pdf`);
    } catch (err) {
      setActionError(err.message);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const workspaceInitial = selectedProposal
    ? selectedProposal
    : { id: `new-${draftNonce}`, clientName: user.businessName || "" };

  const inReviewCount = proposals.filter((p) => p.status === "in_review").length;
  const changesCount = proposals.filter((p) => p.status === "changes_requested").length;
  const approvedCount = proposals.filter((p) => p.status === "approved").length;

  return (
    <div className="aa-portal-section">
      <section className="aa-panel aa-client-proposals-bar" data-reveal="up" aria-label="My proposals">
        <div className="aa-bar-header">
          <div>
            <h2>My proposals</h2>
            <p className="aa-muted">
              Create a draft, submit for review, revise if requested, and download
              the official PDF once approved.
            </p>
          </div>
          <button
            type="button"
            className="aa-btn aa-btn-ghost"
            disabled={saving}
            onClick={startNewProposal}
          >
            + New proposal
          </button>
        </div>

        {!loadingList && !listError && proposals.length > 0 && (
          <div className="aa-kpi-strip" aria-label="Proposal counts">
            <div className="aa-kpi-item">
              <span>Total</span>
              <strong>{proposals.length}</strong>
            </div>
            <div className="aa-kpi-item">
              <span>In review</span>
              <strong>{inReviewCount}</strong>
            </div>
            <div className="aa-kpi-item">
              <span>Changes requested</span>
              <strong>{changesCount}</strong>
            </div>
            <div className="aa-kpi-item">
              <span>Approved PDFs</span>
              <strong>{approvedCount}</strong>
            </div>
          </div>
        )}

        {loadingList ? <p role="status">Loading your proposals…</p> :
          listError ? <p className="aa-banner-error" role="alert">{listError} <button type="button" onClick={() => loadProposals()}>Retry</button></p> :
          proposals.length === 0 && <p className="aa-list-empty">Your saved proposals will appear here. Start with the brief below.</p>}
        {proposals.length > 0 && (
          <div className="aa-proposal-list aa-mt">
            {proposals.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`aa-proposal-row${
                  selectedProposal?.id === item.id ? " is-selected" : ""
                }`}
                disabled={saving}
                onClick={() => handleSelectProposal(item)}
              >
                <div className="aa-row-main">
                  <strong>{item.clientName}</strong>
                  <span className="aa-row-sub">
                    {item.quote?.serviceName || item.serviceId}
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

        {selectedProposal && (
          <div className="aa-selected-status-wrap">
            <StatusProgress status={selectedProposal.status} />
            <div className="aa-selected-status-bar">
              <div className="aa-status-summary">
                <span className={`aa-status aa-status-${selectedProposal.status}`}>
                  {STATUS_LABELS[selectedProposal.status] || selectedProposal.status}
                </span>
                <span className="aa-muted">
                  {selectedProposal.status === "approved"
                    ? `Approved by ${selectedProposal.approvedByName || "Auraa"}`
                    : selectedProposal.status === "in_review"
                    ? "Locked while awaiting admin review."
                    : selectedProposal.status === "changes_requested"
                    ? "Changes requested — update your brief and resubmit."
                    : "Unapproved draft estimate."}
                </span>
              </div>

              <button
                type="button"
                className="aa-btn aa-btn-secondary"
                disabled={!selectedProposal.canDownloadPdf || downloadingPdf}
                onClick={handleDownloadPdf}
                title={
                  selectedProposal.canDownloadPdf
                    ? "Download official approved A4 PDF"
                    : "Available only after admin approval"
                }
              >
                <DownloadIcon />
                {downloadingPdf ? "Downloading PDF..." : "Download official PDF"}
              </button>
            </div>
          </div>
        )}

        {selectedProposal?.clientFeedback && (
          <div
            className={
              selectedProposal.status === "changes_requested"
                ? "aa-warn aa-mt"
                : "aa-ok aa-mt"
            }
            role="status"
          >
            <strong>Admin feedback:</strong> {selectedProposal.clientFeedback}
          </div>
        )}
      </section>

      <ProposalWorkspace
        services={services}
        initialProposal={workspaceInitial}
        defaultClientName={user.businessName || ""}
        readOnly={!canClientEdit}
        isAdminMode={false}
        onFormPayloadChange={setFormPayload}
        onPreviewStateChange={setPreviewState}
        actionButtons={
          <>
            {canClientEdit && (
              <div className="aa-actions">
                <button
                  type="button"
                  className="aa-btn aa-btn-ghost"
                  disabled={saving || previewState.isUpdatingScope || previewState.isGeneratingPreview || !services.length}
                  onClick={() => saveDraftAndMaybeSubmit(false)}
                >
                  {saving ? "Saving..." : "Save draft"}
                </button>
                <button
                  type="button"
                  className="aa-btn aa-btn-secondary"
                  disabled={saving || previewState.isUpdatingScope || previewState.isGeneratingPreview || !services.length}
                  onClick={() => saveDraftAndMaybeSubmit(true)}
                >
                  {selectedProposal?.status === "changes_requested"
                    ? "Revise & resubmit"
                    : "Submit for review"}
                </button>
              </div>
            )}

            {!selectedProposal?.canDownloadPdf && (
              <p className="aa-hint">
                Official branded PDF export unlocks only after an admin approves the
                proposal.
              </p>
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
  );
}

/* ---------- Portal Root ---------- */
export default function App() {
  const portalRootRef = useRef(null);
  const [path, setPath] = useState(() => normalizePath(window.location.pathname));
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [services, setServices] = useState([]);
  const [sessionNotice, setSessionNotice] = useState("");
  const [portalError, setPortalError] = useState("");
  const [bootError, setBootError] = useState("");
  const [isProduction, setIsProduction] = useState(false);

  const isPortalScrolled = useScrollMetrics(portalRootRef, Boolean(user));
  useScrollReveal(portalRootRef, [user?.id, path, services.length]);

  const navigate = (nextPath) => {
    const clean = normalizePath(nextPath);
    if (window.location.pathname !== clean) {
      window.history.pushState({}, "", nextPath);
    }
    setPath(clean);
  };

  useEffect(() => {
    const onPopState = () => setPath(normalizePath(window.location.pathname));
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const refreshServices = async () => {
    try {
      setPortalError("");
      const items = await apiJson("/api/services");
      setServices(items);
    } catch (err) {
      setPortalError(err.message);
      setServices([]);
    }
  };

  const checkSessionAndBoot = async () => {
    setBootError("");
    setAuthChecked(false);
    try {
      const [me] = await Promise.all([
        apiJson("/api/auth/me"),
        fetch("/api/health").then((response) => response.json())
          .then((health) => setIsProduction(health.environment === "production"))
          .catch(() => setIsProduction(true)),
      ]);
      setUser(me);
      await refreshServices();
    } catch (err) {
      if (err.status !== 401) setBootError(err.message);
      setUser(null);
    } finally {
      setAuthChecked(true);
    }
  };

  useEffect(() => {
    checkSessionAndBoot();
  }, []);

  useEffect(() => {
    if (!authChecked || bootError) return;
    if (path === "/accept-invite") return;

    if (!user) {
      if (path !== "/login" && path !== "/") {
        navigate("/login");
      }
      return;
    }

    if (path === "/" || path === "/login") {
      navigate(user.role === "admin" ? "/admin" : "/portal");
    }
  }, [authChecked, user, path, bootError]);

  useEffect(() => {
    if (!user) return;
    const expired = () => {
      setSessionNotice("Your session expired. Sign in again to continue.");
      setUser(null);
      setServices([]);
      navigate("/login");
    };
    window.addEventListener("auraa:expired", expired);
    return () => window.removeEventListener("auraa:expired", expired);
  }, [user]);

  const handleLoggedIn = async (me) => {
    setSessionNotice("");
    setUser(me);
    await refreshServices();
    navigate(me.role === "admin" ? "/admin" : "/portal");
  };

  const handleLogout = async () => {
    try {
      const response = await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "same-origin",
      });
      if (!response.ok && response.status !== 401) throw new Error();
      setSessionNotice("");
      setUser(null);
      setServices([]);
      navigate("/login");
    } catch {
      setPortalError("Sign out failed. Please try again.");
    }
  };

  if (path === "/accept-invite") {
    const token = new URLSearchParams(window.location.search).get("token") || "";
    return (
      <AcceptInvitePage
        token={token}
        onDone={() => {
          navigate("/login");
        }}
      />
    );
  }

  if (!authChecked) {
    return (
      <div className="auraa-app">
        <div className="aa-empty aa-auth-wrap">
          <p className="aa-empty-title">Loading Auraa Portal…</p>
        </div>
      </div>
    );
  }

  if (bootError) return <main className="auraa-app"><section className="aa-panel aa-auth-card">
    <h1>Connection interrupted</h1><p role="alert">{bootError}</p>
    <button className="aa-btn aa-btn-primary" onClick={checkSessionAndBoot}>Try again</button>
  </section></main>;

  if (!user && path === "/") return <LandingPage onSignIn={() => navigate("/login")} />;

  if (!user || path === "/login") {
    return (
      <LoginPage
        onLoggedIn={handleLoggedIn}
        onBackToLanding={() => navigate("/")}
        notice={sessionNotice}
      />
    );
  }

  const isOnAdminRoute = path === "/admin";

  return (
    <div ref={portalRootRef} className="auraa-app aa-portal-shell">
      <div className="aa-scroll-track" aria-hidden="true">
        <div className="aa-scroll-fill" />
      </div>
      <header className={`aa-header aa-portal-header${isPortalScrolled ? " is-scrolled" : ""}`}>
        <div className="aa-header-brand">
          <Wordmark />
          <div>
            <h1>
              {isOnAdminRoute && user.role === "admin"
                ? "Agency review"
                : "Proposal studio"}
            </h1>
            <p className="aa-sub aa-user-identity">
              <span className="aa-user-avatar" aria-hidden="true">
                {userInitials(user.fullName, user.email)}
              </span>
              <span>
                Signed in as <strong>{user.fullName}</strong> ({user.email}) •{" "}
                <span className="aa-role-pill">{user.role}</span>
              </span>
            </p>
          </div>
        </div>

        <div className="aa-header-nav">
          {user.role === "admin" && (
            <>
              <button
                type="button"
                className={`aa-btn ${
                  isOnAdminRoute ? "aa-btn-primary" : "aa-btn-ghost"
                }`}
                onClick={() => navigate("/admin")}
              >
                Admin dashboard
              </button>
              <button
                type="button"
                className={`aa-btn ${
                  !isOnAdminRoute ? "aa-btn-primary" : "aa-btn-ghost"
                }`}
                onClick={() => navigate("/portal")}
              >
                Client estimator
              </button>
            </>
          )}
          <button
            type="button"
            className="aa-btn aa-btn-ghost"
            onClick={handleLogout}
          >
            Log out
          </button>
        </div>
      </header>

      <div className="aa-portal-container">
        {portalError && <p className="aa-banner-error" role="alert">{portalError}</p>}
        {isOnAdminRoute && user.role !== "admin" ? (
          <section className="aa-panel aa-auth-card" role="alert">
            <h2>Access denied</h2>
            <p>
              Admin privileges are required to open the Admin Review Portal.
            </p>
            <div className="aa-actions">
              <button
                type="button"
                className="aa-btn aa-btn-primary"
                onClick={() => navigate("/portal")}
              >
                Back to my proposals
              </button>
            </div>
          </section>
        ) : isOnAdminRoute && user.role === "admin" ? (
          <AdminDashboard
            isProduction={isProduction}
            onCatalogueChanged={refreshServices}
          />
        ) : (
          <ClientDashboard user={user} services={services} />
        )}
      </div>
    </div>
  );
}
