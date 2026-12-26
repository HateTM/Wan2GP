import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getPluginHealth, refreshPluginHealth, type PluginHealthSnapshot } from "../../api/system";
import { isDocumentVisible } from "../../app/visiblePolling";
import { jobsStore } from "../queue/jobsManager";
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

const POLL_WINDOW_MS = 30_000;

function stateBadgeClass(state: string): string {
  if (state === "current") return "vw-badge-ok";
  if (state === "behind" || state === "fork" || state === "stale-refs" || state === "no-remote" || state === "no-upstream-ref") return "vw-badge-warn";
  if (state === "fork-diverged" || state === "upstream-gone" || state === "unreachable") return "vw-badge-err";
  return "vw-muted-badge";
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
      jobsStore.getState().pushToast("error", `Plugin health refresh failed: ${err instanceof Error ? err.message : String(err)}`);
      setPollUntil(null);
    }
  };

  const plugins = snap?.plugins || [];
  const lastFinished = snap?.status.finished_at
    ? new Date(snap.status.finished_at * 1000).toLocaleTimeString()
    : "not scanned remotely yet";

  return (
    <div className="page-stack" data-testid="plugins-view">
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
          <div>
            <h2 style={{ marginBottom: 4 }}>Plugin health</h2>
            <p className="muted" style={{ fontSize: 12, margin: 0 }}>
              Local checkout facts are read instantly; remote fetch runs in the background and never auto-updates plugin code.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            data-testid="plugins-refresh"
            onClick={() => void handleRefresh()}
          >
            Check for updates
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
          {snap?.status.error ? <p className="error-text" style={{ fontSize: 12 }}>{snap.status.error}</p> : null}
        </div>

        <div className="pill-list" style={{ marginTop: 12 }}>
          {KNOWN_STATES.filter((s) => plugins.some((p) => p.state === s)).map((s) => (
            <span key={s} className={`vw-badge ${stateBadgeClass(s)}`}>{s}</span>
          ))}
          <details>
            <summary>All statuses</summary>
            <div className="pill-list">
              {KNOWN_STATES.map((s) => (
                <span key={s} className={`vw-badge ${stateBadgeClass(s)}`}>{s}</span>
              ))}
            </div>
          </details>
        </div>
      </div>

      <div className="card vw-table-wrap" style={{ padding: 8 }}>
        {healthQuery.isLoading ? <p className="muted">Loading plugin health…</p> : null}
        {healthQuery.error ? (
          <div role="alert">
            <p className="error-text">Could not read local plugin data. {String(healthQuery.error)}</p>
            <button type="button" className="btn" disabled={healthQuery.isFetching} onClick={() => void healthQuery.refetch()}>
              Retry local scan
            </button>
          </div>
        ) : null}
        <div className="vw-compact">
          {plugins.map((p) => (
            <details key={p.id}>
              <summary>
                <strong>{p.name || p.id}</strong> · {p.version || "—"} · {p.state}
                {" · "}{p.wangp_compatible == null ? "n/a" : p.wangp_compatible ? "compatible" : "incompatible"}
              </summary>
              <p>{p.id} · Upstream {p.upstream_version || "—"}</p>
              <p>Commits +{p.ahead ?? 0} / −{p.behind ?? 0} · WanGP {p.wan2gp_version || "any"}</p>
              {p.error && <p className="error-text">{p.error}</p>}
            </details>
          ))}
        </div>
        <table className="vw-table" data-testid="plugins-table">
          <thead>
            <tr>
              <th>Plugin</th>
              <th>Installed</th>
              <th>Upstream</th>
              <th>State</th>
              <th>Commits (+ / −)</th>
              <th>WanGP required</th>
              <th>Compatibility</th>
            </tr>
          </thead>
          <tbody>
            {plugins.map((p) => (
              <tr key={p.id} data-plugin-id={p.id} data-plugin-state={p.state}>
                <td>
                  <div style={{ fontWeight: 600 }}>{p.name || p.id}</div>
                  <div className="muted" style={{ fontSize: 11 }}>{p.id}</div>
                  {p.error ? <div className="error-text" style={{ fontSize: 11 }}>{p.error}</div> : null}
                </td>
                <td><code>{p.version || "—"}</code></td>
                <td><code>{p.upstream_version || "—"}</code></td>
                <td><span className={`vw-badge ${stateBadgeClass(p.state)}`} data-testid="plugin-state-badge">{p.state}</span></td>
                <td className="muted">+{p.ahead ?? 0} / −{p.behind ?? 0}</td>
                <td><code>{p.wan2gp_version || "any"}</code></td>
                <td data-testid="plugin-compat-cell">
                  {p.wangp_compatible === true ? (
                    <span className="vw-badge vw-badge-ok" data-compatible="true">compatible</span>
                  ) : p.wangp_compatible === false ? (
                    <span className="vw-badge vw-badge-err" data-compatible="false">incompatible</span>
                  ) : (
                    <span className="vw-badge vw-muted-badge" data-compatible="na">n/a</span>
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
