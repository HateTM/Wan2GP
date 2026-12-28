import { useState } from "react";
import { postJson } from "../../api/client";
import { formatApiError } from "../../utils/format";
import { prepareJobSettings } from "../parameters/parameterState";

interface Plan {
  model: string;
  mode: string;
  checkpoint: { quant: string; packed_layers: number };
  hardware: { gpu: string; sm?: number; ram_free: number; vram_total: number; vram_used: number; wgpkernels?: string };
  profile: number;
  attention: string;
  encoder: string;
  vae: string;
  basis: string;
  reserve: number;
  patch: Record<string, unknown>;
  history: { id: number; seconds: number | null; profile: number; status: string; ram_peak: number; vram_peak: number; swap_growth: number }[];
  notes: string[];
  approval: string;
}

type Settings = Record<string, unknown>;
const gib = (value: number) => (value / 1024).toFixed(1);

export function H3Planner({ settings, model, disabled, run }: {
  settings: Settings; model: string; disabled: boolean; run: (approval: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ source: Settings; plan?: Plan; error?: string }>();
  const current = result?.source === settings ? result : undefined;
  const plan = current?.plan;
  const hw = plan?.hardware;
  const inspect = async () => {
    setBusy(true);
    setResult(undefined);
    try {
      const plan = await postJson<Plan>("h3/preview", prepareJobSettings(settings, model), 15000);
      setResult({ source: settings, plan });
    } catch (error) {
      setResult({ source: settings, error: formatApiError(error) });
    } finally {
      setBusy(false);
    }
  };
  return <section className="card h3-planner" aria-label="H3 optimizer">
    <div className="prompt-head">
      <h3>H3 optimizer</h3>
      <button type="button" className="btn btn-xs" disabled={busy || disabled} onClick={inspect}>
        {busy ? "Checking…" : plan ? "Refresh" : "Check preset"}
      </button>
    </div>
    {current?.error && <span className="error-text" role="alert">{current.error}</span>}
    {!plan && !current?.error && <span>Check local weights and available memory. No download or generation.</span>}
    {plan && hw && <>
      <strong>{plan.model} · {plan.checkpoint.quant} · {plan.mode}</strong>
      <span>{hw.gpu} · SM{hw.sm ?? "?"} · WGPKernels {hw.wgpkernels ?? "unavailable"}</span>
      <span>Free RAM {gib(hw.ram_free)} GiB · VRAM {gib(hw.vram_total - hw.vram_used)} GiB</span>
      <span>Profile {plan.profile} ({plan.basis}) · {plan.attention} · target reserve {gib(plan.reserve)} GiB</span>
      <span>Encoder {plan.encoder} · VAE {plan.vae}</span>
      {Object.entries(plan.patch).map(([key, value]) => <code key={key}>{key} → {String(value)}</code>)}
      {plan.notes.map(note => <span key={note}>{note}</span>)}
      {plan.history.length > 0 && <details>
        <summary>Recent matching runs</summary>
        {plan.history.map(r => <p key={r.id}>Profile {r.profile} · {r.status} · {r.seconds ?? "—"} s
          · sampled RAM/VRAM {gib(r.ram_peak)}/{gib(r.vram_peak)} GiB · swap +{r.swap_growth} MiB</p>)}
      </details>}
      <button type="button" className="btn btn-primary" disabled={disabled}
        onClick={() => run(plan.approval)}>Run with this preset</button>
    </>}
  </section>;
}
