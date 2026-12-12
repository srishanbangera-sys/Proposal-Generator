import { useEffect, useState } from "react";
import "./app.css";
import AdminDashboard from "./AdminDashboard.jsx";
import ProposalWorkspace, {
  Wordmark,
  validateProposalInputs,
} from "./ProposalWorkspace.jsx";
import { apiJson, downloadProtectedPdf } from "./api.js";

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

function LoginPage({ onLoggedIn }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState([]);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/demo-accounts")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data?.enabled && Array.isArray(data.accounts)) {
          setDemoAccounts(data.accounts);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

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

  const handleQuickDemoLogin = async (account) => {
    setEmail(account.email);
    setPassword(account.password);
    await authenticate(account.email, account.password);
  };

  return (
    <div className="auraa-app">
      <header className="aa-header">
        <Wordmark />
        <div>
          <h1>Client &amp; Admin Portal</h1>
          <p className="aa-sub">
            Sign in with your invited Auraa account to manage proposals.
          </p>
        </div>
      </header>

      <main className="aa-auth-wrap">
        <section className="aa-panel aa-auth-card" aria-labelledby="aa-login-heading">
          <h2 id="aa-login-heading">Sign in</h2>
          <p className="aa-panel-lead">
            {demoAccounts.length > 0
              ? "Sign in with your account credentials or pick a ready local test account below."
              : "Access is invite-only. Use the credentials you set when accepting your invitation."}
          </p>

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
              <input
                id="aa-login-password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <div className="aa-actions">
              <button
                type="submit"
                className="aa-btn aa-btn-primary"
                disabled={submitting}
              >
                {submitting ? "Signing in..." : "Sign in"}
              </button>
            </div>

            {error && (
              <p className="aa-banner-error" role="alert">
                {error}
              </p>
            )}
          </form>

          {demoAccounts.length > 0 && (
            <div className="aa-demo-box" aria-label="Local test accounts">
              <p className="aa-demo-title">Local test accounts (ready to use)</p>
              <div className="aa-demo-buttons">
                {demoAccounts.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    className="aa-btn aa-btn-ghost aa-demo-btn"
                    disabled={submitting}
                    onClick={() => handleQuickDemoLogin(acc)}
                  >
                    <span>Sign in: {acc.label}</span>
                    <code>{acc.email}</code>
                  </button>
                ))}
              </div>
            </div>
          )}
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
      const list = await apiJson("/api/proposals");
      setProposals(list);
      const targetId = selectId || selectedProposal?.id;
      if (targetId) {
        const match = list.find((p) => p.id === targetId);
        if (match) setSelectedProposal(match);
      }
    } catch (err) {
      setActionError(err.message);
    }
  };

  useEffect(() => {
    loadProposals();
  }, []);

  const startNewProposal = () => {
    setSelectedProposal(null);
    setDraftNonce((n) => n + 1);
    setActionError("");
    setActionNotice("");
  };

  const handleSelectProposal = async (item) => {
    setActionError("");
    setActionNotice("");
    try {
      const fresh = await apiJson(`/api/proposals/${item.id}`);
      setSelectedProposal(fresh);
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

      if (shouldSubmit) {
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

  return (
    <div className="aa-portal-section">
      <section className="aa-panel aa-client-proposals-bar" aria-label="My proposals">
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
            onClick={startNewProposal}
          >
            + New proposal
          </button>
        </div>

        {proposals.length > 0 && (
          <div className="aa-proposal-list aa-mt" role="list">
            {proposals.map((item) => (
              <button
                key={item.id}
                type="button"
                role="listitem"
                className={`aa-proposal-row${
                  selectedProposal?.id === item.id ? " is-selected" : ""
                }`}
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
              {downloadingPdf ? "Downloading PDF..." : "Download official PDF"}
            </button>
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
                  disabled={saving || services.length === 0}
                  onClick={() => saveDraftAndMaybeSubmit(false)}
                >
                  {saving ? "Saving..." : "Save draft"}
                </button>
                <button
                  type="button"
                  className="aa-btn aa-btn-secondary"
                  disabled={saving || services.length === 0}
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
  const [path, setPath] = useState(() => normalizePath(window.location.pathname));
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [services, setServices] = useState([]);
  const [isProduction, setIsProduction] = useState(false);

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
      const items = await apiJson("/api/services");
      setServices(items);
    } catch {
      setServices([]);
    }
  };

  const checkSessionAndBoot = async () => {
    try {
      const [me, healthRes] = await Promise.all([
        apiJson("/api/auth/me"),
        fetch("/api/health").then((r) => (r.ok ? r.json() : null)).catch(() => null),
      ]);
      setUser(me);
      setIsProduction(healthRes?.environment === "production");
      await refreshServices();
    } catch {
      setUser(null);
    } finally {
      setAuthChecked(true);
    }
  };

  useEffect(() => {
    checkSessionAndBoot();
  }, []);

  useEffect(() => {
    if (!authChecked) return;
    if (path === "/accept-invite") return;

    if (!user) {
      if (path !== "/login") {
        navigate("/login");
      }
      return;
    }

    if (path === "/" || path === "/login") {
      navigate(user.role === "admin" ? "/admin" : "/portal");
    }
  }, [authChecked, user, path]);

  const handleLoggedIn = async (me) => {
    setUser(me);
    await refreshServices();
    navigate(me.role === "admin" ? "/admin" : "/portal");
  };

  const handleLogout = async () => {
    try {
      await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "same-origin",
      });
    } finally {
      setUser(null);
      setServices([]);
      navigate("/login");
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

  if (!user || path === "/login") {
    return <LoginPage onLoggedIn={handleLoggedIn} />;
  }

  const isOnAdminRoute = path === "/admin";

  return (
    <div className="auraa-app">
      <header className="aa-header aa-portal-header">
        <div className="aa-header-brand">
          <Wordmark />
          <div>
            <h1>
              {isOnAdminRoute && user.role === "admin"
                ? "Admin Review Portal"
                : "Client Proposal Portal"}
            </h1>
            <p className="aa-sub">
              Signed in as <strong>{user.fullName}</strong> ({user.email}) •{" "}
              <span className="aa-role-pill">{user.role}</span>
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
