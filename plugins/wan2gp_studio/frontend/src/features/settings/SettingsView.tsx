import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getApiBase } from "../../api/client";
import { getEnvironment, getHealth, getLicenses } from "../../api/system";
import "../views.css";

export function SettingsView() {
  const environment = useQuery({ queryKey: ["system", "environment"], queryFn: getEnvironment });
  const health = useQuery({ queryKey: ["system", "health"], queryFn: getHealth });
  const [showLicenses, setShowLicenses] = useState(false);
  const [activeLicense, setActiveLicense] = useState(0);

  const licensesQuery = useQuery({
    queryKey: ["licenses"],
    queryFn: getLicenses,
    enabled: showLicenses,
    staleTime: 300_000,
  });

  let fullApiUrl = getApiBase();
  try {
    fullApiUrl = new URL(getApiBase(), window.location.origin).href;
  } catch {
    // keep raw base
  }
  const studioHref = typeof window !== "undefined" ? window.location.href.split("#")[0] : "/studio/";
  const legacyStudioHref = (() => {
    try {
      return new URL("legacy/", studioHref).href;
    } catch {
      return `${studioHref.replace(/\/$/, "")}/legacy/`;
    }
  })();
  const coreVersion = environment.data?.core.version || "?";
  const pluginVersion = health.data?.version || "?";
  const plugins = environment.data?.plugins || [];

  return (
    <div className="page-stack" data-testid="settings-view">
      <div className="cards-grid">
        <section className="card" data-testid="settings-versions-card">
          <h3>Versions &amp; runtime</h3>
          <dl className="kv">
            <dt>WanGP core</dt>
            <dd data-testid="settings-core-version">{coreVersion}</dd>
            <dt>Studio plugin</dt>
            <dd data-testid="settings-plugin-version">{pluginVersion}</dd>
            <dt>Runtime</dt>
            <dd>{environment.data?.core.runtime || health.data?.runtime || "?"}</dd>
            <dt>Session</dt>
            <dd>{health.data?.session || "?"}</dd>
          </dl>
        </section>

        <section className="card" data-testid="settings-api-card">
          <h3>API base URL</h3>
          <p className="muted" style={{ fontSize: 12 }}>Resolved from &lt;meta name="studio-api-base"&gt; — never root /api/.</p>
          <p style={{ marginBottom: 4 }}><code data-testid="settings-api-base">{getApiBase()}</code></p>
          <p><code className="muted" data-testid="settings-api-url">{fullApiUrl}</code></p>
        </section>

        <section className="card" data-testid="settings-links-card">
          <h3>Interface links</h3>
          <p className="muted" style={{ fontSize: 12 }}>
            <code>/studio/</code> serves this React SPA. The transitional classic UI is kept at <code>/studio/legacy/</code> until removal sign-off; WanGP Gradio lives at <code>/</code>.
          </p>
          <div className="vw-btn-row">
            <a className="btn btn-secondary btn-sm" href="/" data-testid="settings-open-wangp">Open WanGP UI (/)</a>
            <a className="btn btn-secondary btn-sm" href={legacyStudioHref} target="_blank" rel="noopener noreferrer" data-testid="settings-open-classic-studio">
              Open classic Studio (/studio/legacy/)
            </a>
            <a className="btn btn-secondary btn-sm" href={studioHref} target="_blank" rel="noopener noreferrer" data-testid="settings-open-studio-tab">
              Open /studio/ in new tab
            </a>
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              data-testid="settings-licenses-toggle"
              onClick={() => setShowLicenses((v) => !v)}
            >
              {showLicenses ? "Hide licenses" : "View licenses"}
            </button>
          </div>
        </section>
      </div>

      {showLicenses ? (
        <section className="card" data-testid="settings-licenses-panel">
          <h3>Licenses &amp; third-party notices</h3>
          <div className="pill-list">
            {(licensesQuery.data?.licenses || []).map((item, index) => (
              <button
                key={item.id}
                type="button"
                className={`btn btn-quiet btn-sm${activeLicense === index ? " active" : ""}`}
                style={activeLicense === index ? { borderColor: "var(--accent-2)" } : undefined}
                onClick={() => setActiveLicense(index)}
              >
                {item.title}
              </button>
            ))}
          </div>
          {licensesQuery.isLoading ? <p className="muted">Loading license texts…</p> : null}
          {licensesQuery.data?.licenses?.[activeLicense] ? (
            <div className="vw-license-box" style={{ marginTop: 10 }} data-testid="license-text">
              {licensesQuery.data.licenses[activeLicense].text}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="card vw-table-wrap" data-testid="settings-registry-card">
        <h3>Integration registry (/api/environment)</h3>
        {environment.isLoading ? <p className="muted">Loading environment…</p> : null}
        <table className="vw-table" data-testid="settings-registry-table">
          <thead>
            <tr>
              <th>Plugin</th>
              <th>State</th>
              <th>Integration</th>
              <th>Version</th>
              <th>Capabilities</th>
              <th>License</th>
            </tr>
          </thead>
          <tbody>
            {plugins.map((p) => (
              <tr key={p.id} data-plugin-id={p.id}>
                <td><code>{p.id}</code></td>
                <td>
                  <span
                    className={`vw-badge ${p.state === "enabled" ? "vw-badge-ok" : p.state === "disabled" ? "vw-badge-err" : "vw-muted-badge"}`}
                    data-testid="env-state-badge"
                  >
                    {p.state}
                  </span>
                </td>
                <td><span className="vw-badge">{p.integration}</span></td>
                <td className="muted">{p.version || "—"}</td>
                <td>
                  {p.capabilities.length ? (
                    <div className="pill-list" style={{ marginTop: 0 }}>
                      {p.capabilities.map((cap) => <span key={cap} className="chip">{cap}</span>)}
                    </div>
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
                <td className="muted">{p.license || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
