import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getApiBase } from "../../api/client";
import { getEnvironment, getHealth, getLicenses } from "../../api/system";
import { formatApiError } from "../../utils/format";
import "../views.css";
import { pluginStateLabel, sessionLabel } from "../system/statusLabels";

const INTEGRATION_LABELS: Record<string, string> = {
  L1: "L1 · Tab link",
  L2: "L2 · Supported interfaces",
  L3: "L3 · Bundled code",
};

function integrationLabel(level: string): string {
  return INTEGRATION_LABELS[level] || level;
}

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
    fullApiUrl = new URL(getApiBase(), document.baseURI).href;
  } catch {
    // keep raw base
  }
  const standalone = new URL(window.location.href);
  const embedded = standalone.searchParams.get("embedded") === "1";
  standalone.searchParams.delete("embedded");
  standalone.hash = "";
  const studioHref = standalone.href;
  const coreVersion = environment.data?.core.version || "?";
  const pluginVersion = health.data?.version || "?";
  const plugins = environment.data?.plugins || [];

  return (
    <div className="page-stack" data-testid="settings-view">
      <div className="gen-page-head">
        <div>
          <h2>Settings</h2>
          <p className="muted">Plugin versions, interface links, licenses and the integration registry for installed plugins.</p>
        </div>
      </div>

      <div className="cards-grid">
        <section className="card" data-testid="settings-versions-card">
          <h3>Versions &amp; runtime</h3>
          <dl className="kv">
            <dt>WanGP core</dt>
            <dd data-testid="settings-core-version">{coreVersion}</dd>
            <dt>Cockpit plugin</dt>
            <dd data-testid="settings-plugin-version">{pluginVersion}</dd>
            <dt>Runtime</dt>
            <dd>{environment.data?.core.runtime || health.data?.runtime || "?"}</dd>
            <dt>Session</dt>
            <dd>{sessionLabel(health.data?.session)}</dd>
          </dl>
        </section>

        <section className="card" data-testid="settings-api-card">
          <h3>Advanced diagnostics</h3>
          <p className="muted" style={{ fontSize: 12 }}>Technical endpoints used by this Cockpit tab when WanGP is mounted under a reverse proxy.</p>
          <dl className="kv">
            <dt>API base URL</dt>
            <dd><code data-testid="settings-api-base">{getApiBase()}</code></dd>
            <dt>Resolved URL</dt>
            <dd><code className="muted" data-testid="settings-api-url">{fullApiUrl}</code></dd>
          </dl>
        </section>

        <section className="card" data-testid="settings-links-card">
          <h3>Interface links</h3>
          <p className="muted" style={{ fontSize: 12 }}>
            {embedded ? "Cockpit is embedded in the WanGP tab." : "Cockpit is open in a standalone tab."}
          </p>
          <div className="vw-btn-row">
            <a className="btn btn-secondary btn-sm" href="/" target="_blank" rel="noopener noreferrer" data-testid="settings-open-wangp">Open WanGP UI</a>
            <a className="btn btn-secondary btn-sm" href={studioHref} target="_blank" rel="noopener noreferrer" data-testid="settings-open-studio-tab">
              Open Cockpit standalone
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
        <h3>Integration registry</h3>
        <p className="muted" style={{ fontSize: 12 }}>
          Integration level describes how a plugin connects to WanGP; the capabilities column lists interfaces it exposes.
        </p>
        <details>
          <summary>Integration levels explained</summary>
          <p><strong>{integrationLabel("L1")}</strong> — opens the plugin’s WanGP tab.</p>
          <p><strong>{integrationLabel("L2")}</strong> — uses the plugin’s supported interfaces within WanGP.</p>
          <p><strong>{integrationLabel("L3")}</strong> — includes code that the plugin license allows Cockpit to redistribute.</p>
        </details>
        {environment.isLoading ? <p className="muted">Loading environment…</p> : null}
        {environment.error ? (
          <p className="error-text" role="alert">{formatApiError(environment.error, "Could not load the integration registry.")}</p>
        ) : null}
        <div className="vw-compact">
          {plugins.map((p) => (
            <details key={p.id}>
              <summary><strong>{p.id}</strong> · {pluginStateLabel(p.state)} · {p.version || "—"}</summary>
              <p>{integrationLabel(p.integration)} · {p.license || "—"}</p>
              <p>{p.capabilities?.join(", ") || "—"}</p>
            </details>
          ))}
        </div>
        <table className="vw-table" data-testid="settings-registry-table">
          <thead>
            <tr>
              <th>Plugin</th>
              <th>State</th>
              <th title="L1 opens the plugin's tab, L2 uses supported interfaces, L3 bundles compatible code">Integration</th>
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
                    {pluginStateLabel(p.state)}
                  </span>
                </td>
                <td><span className="vw-badge">{integrationLabel(p.integration)}</span></td>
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
