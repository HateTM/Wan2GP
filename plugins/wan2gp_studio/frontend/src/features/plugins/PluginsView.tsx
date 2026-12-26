import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getPluginHealth, refreshPluginHealth, type PluginHealthSnapshot } from "../../api/system";
import { isDocumentVisible } from "../../app/visiblePolling";
import { jobsStore } from "../queue/jobsManager";
import { formatApiError, formatCount } from "../../utils/format";
import "../views.css";

const KNOWN_STATES = [
  "current",
  "behind",
  "fork",
  "fork-diverged",
  "fork-detached",
  "stale-refs",
  "upstream-gone",
  "fork-unavailable",
  "built-in",
  "no-remote",
  "no-upstream-ref",
  "unreachable",
];

const STATE_LABELS: Record<string, string> = {
  current: "Up to date",
  behind: "Updates available",
  fork: "Own fork",
  "fork-diverged": "Diverged fork",
  "fork-detached": "Detached fork",
  "stale-refs": "Stale remote refs",
  "upstream-gone": "Upstream unavailable",
  "fork-unavailable": "Fork details unavailable",
  "built-in": "Built in",
  "no-remote": "No remote configured",
  "no-upstream-ref": "No upstream branch",
  unreachable: "Repository unreachable",
};

const POLL_WINDOW_MS = 30_000;

function stateLabel(state: string): string {
  return STATE_LABELS[state] || "Unknown state";
}

function stateBadgeClass(state: string): string {
  if (state === "current") return "vw-badge-ok";
  if (state === "behind" || state === "fork" || state === "stale-refs" || state === "no-remote" || state === "no-upstream-ref") return "vw-badge-warn";
  if (state === "fork-diverged" || state === "upstream-gone" || state === "unreachable") return "vw-badge-err";
  return "vw-muted-badge";
}

function compatibilityText(value: boolean | null | undefined): string {
  if (value === true) return "Compatible";
  if (value === false) return "Incompatible";
  return "Not reported";
}

export function PluginsView() {
  const queryClient = useQueryClient();
  const [pollUntil, setPollUntil] = useState<number | null>(null);
  const [gaveUp, setGaveUp] = useState(false);

  const healthQuery = useQuery({
    queryKey: ["plugins", "health"],
    queryFn: getPluginHealth,
    refetchInterval: () => {
      if (!isDocumentVisible()) return false;
      if (pollUntil === null || gaveUp) return false;
      if (Date.now() >= pollUntil) return false;
      const cached = queryClient.getQueryData<PluginHealthSnapshot>(["plugins", "health"]);
      if (cached && cached.status.state !== "running") return false;
      return 2000;
    },
    refetchIntervalInBackground: false,
  });

  const snap = healthQuery.data;
  const scanning = snap?.status.state === "running";

  // If arriving while a background scan is already running, bound the poll to 30 s.
  useEffect(() => {
    if (scanning && pollUntil === null && !gaveUp) {
      setPollUntil(Date.now() + POLL_WINDOW_MS);
    }
  }, [scanning, pollUntil, gaveUp]);

  // Stop polling once the scan finishes; expire after 30 s with a manual-refresh hint.
  useEffect(() => {
    if (!scanning && pollUntil !== null) {
      setPollUntil(null);
    }
  }, [scanning, pollUntil]);

  useEffect(() => {
    if (pollUntil === null) return;
    const remaining = Math.max(0, pollUntil - Date.now());
    const timer = window.setTimeout(() => {
      const cached = queryClient.getQueryData<PluginHealthSnapshot>(["plugins", "health"]);
      if (cached?.status.state === "running") setGaveUp(true);
      setPollUntil(null);
    }, remaining);
    return () => window.clearTimeout(timer);
  }, [pollUntil, queryClient]);

  const handleRefresh = async () => {
    setGaveUp(false);
    setPollUntil(Date.now() + POLL_WINDOW_MS);
    try {
      const updated = (await refreshPluginHealth()) as PluginHealthSnapshot;
      if (updated && updated.status) {
        queryClient.setQueryData(["plugins", "health"], updated);
        if (updated.status.state !== "running") {
          setPollUntil(null);
          return;
        }
      }
      await queryClient.invalidateQueries({ queryKey: ["plugins", "health"] });
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not refresh plugin health."));
      setPollUntil(null);
    }
  };

  const plugins = snap?.plugins || [];
  const presentStates = KNOWN_STATES.filter((s) => plugins.some((p) => p.state === s));
  const lastFinished = snap?.status.finished_at
    ? new Date(snap.status.finished_at * 1000).toLocaleTimeString()
    : "not checked remotely yet";

  return (
    <div className="page-stack" data-testid="plugins-view">
      <div className="gen-page-head">
        <div>
          <h2>Plugin health</h2>
          <p className="muted">Read-only diagnostic: local checkout facts load instantly, remote fetch runs in the background, and your plugin files are never changed.</p>
        </div>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
          <div>
            <h3 style={{ marginBottom: 4 }}>Checkout status</h3>
            <p className="muted" style={{ fontSize: 12, margin: 0 }}>
              Refresh health only queries git metadata; it never downloads or updates plugins.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            data-testid="plugins-refresh"
            onClick={() => void handleRefresh()}
          >
            Refresh health
          </button>
        </div>

        <div style={{ marginTop: 12 }} data-testid="plugin-scan-status" data-scanning={String(scanning)}>
          {scanning && !gaveUp ? (
            <span className="vw-badge vw-badge-warn">Remote scan in progress…</span>
          ) : gaveUp ? (
            <span className="vw-badge vw-badge-warn" data-testid="plugin-scan-timeout">
              Results will arrive later — refresh manually
            </span>
          ) : (
            <span className="muted" style={{ fontSize: 12 }}>Last remote check: {lastFinished}</span>
          )}
          {snap?.status.error ? <p className="error-text" style={{ fontSize: 12 }} role="alert">{formatApiError(snap.status.error, "Remote health check failed.")}</p> : null}
        </div>

        <div className="pill-list" style={{ marginTop: 12 }} aria-label="Plugin states present">
          {presentStates.map((s) => (
            <span key={s} className={`vw-badge ${stateBadgeClass(s)}`} title={`${stateLabel(s)} (${s})`}>
              {stateLabel(s)} <span className="pf-mono-secondary">{s}</span>
            </span>
          ))}
          <details>
            <summary>All statuses</summary>
            <div className="pill-list">
              {KNOWN_STATES.map((s) => (
                <span key={s} className={`vw-badge ${stateBadgeClass(s)}`} title={`${stateLabel(s)} (${s})`}>
                  {stateLabel(s)} <span className="pf-mono-secondary">{s}</span>
                </span>
              ))}
            </div>
          </details>
        </div>
      </div>

      <div className="card vw-table-wrap" style={{ padding: 8 }}>
        {healthQuery.isLoading ? <p className="muted">Loading plugin health…</p> : null}
        {healthQuery.error ? (
          <div role="alert">
            <p className="error-text">{formatApiError(healthQuery.error, "Could not read local plugin data.")}</p>
            <button type="button" className="btn" disabled={healthQuery.isFetching} onClick={() => void healthQuery.refetch()}>
              Retry local scan
            </button>
          </div>
        ) : null}
        <p className="muted" style={{ fontSize: 12, margin: "4px 8px 10px" }} data-testid="plugins-count">
          {formatCount(plugins.length, "plugin")} found. State describes how the local checkout compares with its upstream; commits show ahead / behind from upstream.
        </p>
        <div className="vw-compact">
          {plugins.map((p) => (
            <details key={p.id}>
              <summary>
                <strong>{p.name || p.id}</strong> · {p.version || "—"} · {stateLabel(p.state)} · {compatibilityText(p.wangp_compatible)}
              </summary>
              <p>{p.id} · Upstream {p.upstream_version || "not reported"}</p>
              <p>Commits +{p.ahead ?? 0} / −{p.behind ?? 0} · WanGP required {p.wan2gp_version || "any"}</p>
              {p.error && <p className="error-text">{p.error}</p>}
            </details>
          ))}
        </div>
        <table className="vw-table" data-testid="plugins-table">
          <thead>
            <tr>
              <th title="Plugin folder name and detected metadata">Plugin</th>
              <th title="Version of the checkout installed in plugins/">Installed</th>
              <th title="Latest version reported by the plugin's upstream repository">Upstream</th>
              <th title="How this checkout relates to its upstream repository">State</th>
              <th title="Commits ahead of / behind upstream">Commits (+ / −)</th>
              <th title="Minimum WanGP version declared by the plugin">WanGP required</th>
              <th title="Whether the plugin declares compatibility with this WanGP version">Compatibility</th>
            </tr>
          </thead>
          <tbody>
            {plugins.map((p) => (
              <tr key={p.id} data-plugin-id={p.id} data-plugin-state={p.state}>
                <td>
                  <div style={{ fontWeight: 600 }}>{p.name || p.id}</div>
                  <div className="muted" style={{ fontSize: 11.5 }}>{p.id}</div>
                  {p.error ? <div className="error-text" style={{ fontSize: 11.5 }}>{p.error}</div> : null}
                </td>
                <td><code>{p.version || "—"}</code></td>
                <td><code>{p.upstream_version || "—"}</code></td>
                <td>
                  <span className={`vw-badge ${stateBadgeClass(p.state)}`} data-testid="plugin-state-badge" title={`${stateLabel(p.state)} (${p.state})`}>
                    {stateLabel(p.state)}
                  </span>
                </td>
                <td className="muted">+{p.ahead ?? 0} / −{p.behind ?? 0}</td>
                <td><code>{p.wan2gp_version || "any"}</code></td>
                <td data-testid="plugin-compat-cell">
                  {p.wangp_compatible === true ? (
                    <span className="vw-badge vw-badge-ok" data-compatible="true">Compatible</span>
                  ) : p.wangp_compatible === false ? (
                    <span className="vw-badge vw-badge-err" data-compatible="false">Incompatible</span>
                  ) : (
                    <span className="vw-badge vw-muted-badge" data-compatible="na">Not reported</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!plugins.length && !healthQuery.isLoading ? <p className="muted">No plugin folders found.</p> : null}
      </div>
    </div>
  );
}
