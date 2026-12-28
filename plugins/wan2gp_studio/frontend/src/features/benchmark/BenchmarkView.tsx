import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch, apiUrl, postJson } from "../../api/client";
import { cancelJob } from "../../api/jobs";
import { uploadMediaFile } from "../../api/media";
import { formatApiError } from "../../utils/format";
import { MediaPickerDialog } from "../media/MediaPickerDialog";
import { validateMediaFile } from "../parameters/mediaRoles";
import "./benchmark.css";

type ModelOption = { id: string; name: string; family: string; status: string; available: boolean;
  kind: string; attention: string[]; modes: string[]; start_image: boolean; text_to_video: boolean;
  resolutions?: Array<{ label: string; value: string }>; default_resolution?: string };
type ModelsFeed = { models: ModelOption[]; prompt: string; profiles: number[]; modes?: string[] };
type Scenario = { model: string; mode?: string; resolution?: string; profile: number; attention: string; seed: number; model_name?: string };
type Review = Scenario & { suggested: number; approval: string; reserve: number; notes: string[];
  hardware: { ram_free: number; vram_total: number; vram_used: number; gpu: string } };
type Run = Scenario & { id: string; stamp: number; status: string; video: boolean; source: string; latest?: string; updated?: number;
  preview?: number; seconds?: number; ram?: number; vram?: number; swap?: number; frames?: number;
  audio?: number; multiple?: number; oom: boolean; suggested?: number; points: number[][] };
type AutoProgress = { status: string; current: number; total: number; completed: number;
  candidate?: { profile: number; attention: string };
  results?: Array<{ profile: number; attention: string; status: string; id?: string; oom?: boolean }> };
type ActiveRun = Run & { progress: number; phase: string; auto?: AutoProgress };
type Feed = { rows: Run[]; prompt: string; active?: ActiveRun };
type StartImage = { path: string; id?: string; name: string };
const names: Record<string, string> = { fast: "FastH3 Omni NVFP4", dasiwa: "DaSiWa v6 Turbo W4A8" };
const modes: Record<string, string> = { sdpa: "SDPA", sageadaptative: "SageGP Adaptive", sage2: "Sage2", vsa: "VSA",
  flash: "Flash", sage: "Sage", sage3: "Sage 3", sol3: "SOL3", auto: "Auto" };
const fmt = (n?: number, digits = 0) => n == null ? "—" : n.toFixed(digits);
const fps = (r: Run) => r.frames && r.seconds ? r.frames / r.seconds : undefined;
const modelName = (r: { model: string; model_name?: string }) => r.model_name || names[r.model] || r.model;
const modeName = (mode: string) => modes[mode] || mode || "default";
const testModes = ["ti2v", "fl2v", "ref2v"];
const testModeNames: Record<string, string> = { ti2v: "TI2V · text / start image", fl2v: "FL2V · first & last frame",
  ref2v: "REF2V · reference image" };
const testModeShort: Record<string, string> = { ti2v: "TI2V", fl2v: "FL2V", ref2v: "REF2V" };
const modeLabel = (mode?: string) => testModeShort[mode || "ti2v"] || mode || "TI2V";
const label = (r: Scenario) => modelName(r) + " · " + (r.resolution ? r.resolution + " · " : "") + modeLabel(r.mode) + " · P" + r.profile + " · " + modeName(r.attention);
const url = (r: Run) => apiUrl("h3/tests/" + encodeURIComponent(r.id) + "/video");

function exportRuns(rows: Run[]) {
  const values = rows.map(r => [new Date(r.stamp * 1000).toISOString(), r.source, modelName(r), modeLabel(r.mode), r.resolution || "", r.seed,
    r.profile, r.suggested, modeName(r.attention), r.status, r.seconds, r.preview, fps(r), r.ram, r.vram, r.swap, r.oom, r.frames, r.audio]);
  const heading = "utc,source,model,mode,resolution,seed,profile,recommended,attention,status,seconds,preview_s,fps,ram_mib,vram_mib,swap_growth_mib,oom,frames,audio_db";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([[heading, ...values.map(v => v.join(","))].join("\r\n")], { type: "text/csv" }));
  a.download = "benchmarks.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

function Compare({ runs, pair, choose }: { runs: Run[]; pair: Run[]; choose: (i: number, id: string) => void }) {
  const videos = useRef<(HTMLVideoElement | null)[]>([]);
  const [sound, setSound] = useState(0);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(124 / 24);
  const [error, setError] = useState("");
  const max = Math.max(1, ...pair.map(r => r.seconds || 0));
  const seek = (value: number) => {
    setTime(value);
    videos.current.forEach(v => { if (v) { v.pause(); v.currentTime = value; } });
  };
  const play = async () => {
    seek(0);
    setError("");
    try { await Promise.all(videos.current.map(v => v?.play())); }
    catch { setError("Playback unavailable. Check that the clips still exist."); }
  };
  return <section className="card h3-comparison">
    <div className="h3-line"><h3>Compare clips</h3><span className="muted">{time.toFixed(2)} / {duration.toFixed(2)} s</span></div>
    {pair.length === 2 && pair[0].seed !== pair[1].seed && <p className="h3-warn">Different seeds. Visual results may vary.</p>}
    <div className="h3-pair">{pair.map((r, i) => <article key={i}>
      <select aria-label={"Clip " + (i ? "B" : "A")} value={r.id} onChange={e => { seek(0); choose(i, e.target.value); }}>
        {runs.map(x => <option key={x.id} value={x.id}>{label(x)} · {x.id.slice(0, 12)}</option>)}
      </select>
      <video ref={el => { videos.current[i] = el; }} muted={i !== sound} src={url(r)} controls playsInline preload="metadata"
        onLoadedMetadata={i ? undefined : e => {
          const value = e.currentTarget.duration;
          if (Number.isFinite(value) && value > 0) setDuration(value);
        }}
        onTimeUpdate={i ? undefined : e => setTime(e.currentTarget.currentTime)} />
      <div className="h3-line"><strong>{fmt(r.seconds, 1)} s</strong><span>{fmt(fps(r), 2)} fps</span><span>{fmt(r.vram)} MiB VRAM</span></div>
      <svg viewBox="0 0 400 64" preserveAspectRatio="none" role="img" aria-label="VRAM over time">
        <path stroke="var(--line)" d="M0 1H400 M0 32H400 M0 63H400" />
        <polyline fill="none" stroke={i ? "var(--green)" : "var(--accent-2)"} strokeWidth="2"
          points={r.points.map(p => [400 * p[0] / max, 63 - 62 * Math.min(1, p[1] / 12288)].join(",")).join(" ")} />
      </svg>
      <small>VRAM 0–12 GiB · 0–{fmt(max)} s</small>
      <small>Audio {fmt(r.audio, 1)} dBFS{r.multiple != null ? ` · Multiple red objects ${fmt(r.multiple)} frames` : ""}</small>
    </article>)}</div>
    <input aria-label="Shared time" type="range" min="0" max={duration} step="0.05" value={Math.min(time, duration)} onChange={e => seek(Number(e.target.value))} />
    <div className="h3-line">
      <button className="btn btn-primary" onClick={play}>Play from start</button>
      <button className="btn" onClick={() => videos.current.forEach(v => v?.pause())}>Pause</button>
      {pair.length > 1 && <button className="btn" onClick={() => setSound(1 - sound)}>Audio · {sound ? "B" : "A"}</button>}
    </div>
    {error && <p role="alert">{error}</p>}
  </section>;
}

export default function BenchmarkView() {
  const [form, setForm] = useState<Scenario>({ model: "", mode: "ti2v", resolution: "", profile: 5, attention: "sdpa", seed: 507012 });
  const [prompt, setPrompt] = useState<string>();
  const [review, setReview] = useState<Review>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pair, setPair] = useState<string[]>([]);
  const [failed, setFailed] = useState(false);
  const [startImage, setStartImage] = useState<StartImage | null>(null);
  const [imageBusy, setImageBusy] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const startFileInput = useRef<HTMLInputElement | null>(null);
  const uploadController = useRef<AbortController | null>(null);
  const models = useQuery({ queryKey: ["h3-tests-models"], queryFn: () => apiFetch<ModelsFeed>("h3/tests/models"),
    staleTime: 60000, retry: 1 });
  const feed = useQuery({ queryKey: ["h3-tests"], queryFn: () => apiFetch<Feed>("h3/tests"),
    refetchInterval: query => query.state.data?.active || query.state.data?.rows.some(r => r.status === "pending") ? 1800 : 12000, refetchIntervalInBackground: false, retry: 1 });
  const options = models.data?.models || [];
  const profileOptions = models.data?.profiles?.length ? models.data.profiles : [0, 4, 4.5, 5];
  const defaultPrompt = models.data?.prompt ?? feed.data?.prompt ?? "";
  const promptValue = prompt ?? defaultPrompt;
  const rows = feed.data?.rows || [];
  const active = feed.data?.active;
  const external = rows.find(r => r.status === "pending" && Date.now() / 1000 - (r.updated || 0) < 60);
  const sample = external?.points.at(-1);
  const clips = rows.filter(r => r.video);
  const completed = rows.filter(r => r.status === "completed");
  const a = clips.find(r => r.id === pair[0]) || clips[0];
  const b = clips.find(r => r.id === pair[1]) || clips.find(r => r.model !== a?.model) || clips[1];
  const selected = options.find(m => m.id === form.model);
  const testMode = form.mode || "ti2v";
  const supportedModes = selected?.modes?.length ? selected.modes : testModes;
  const attentionOptions = selected?.attention?.length ? selected.attention : [form.attention].filter(Boolean);
  const resolutionOptions = selected?.resolutions?.length
    ? selected.resolutions
    : selected?.default_resolution ? [{ label: selected.default_resolution, value: selected.default_resolution }] : [];
  const resolutionValue = resolutionOptions.some(item => item.value === form.resolution)
    ? form.resolution || ""
    : (selected?.default_resolution || resolutionOptions[0]?.value || "");
  const resolutionValid = !resolutionOptions.length || resolutionOptions.some(item => item.value === resolutionValue);
  const resolutionLabel = resolutionOptions.find(item => item.value === resolutionValue)?.label
    || resolutionValue || "Model default resolution";
  const seedValid = Number.isInteger(form.seed) && form.seed >= 0 && form.seed <= 2147483647;
  const startUsable = Boolean(selected?.start_image) && testMode !== "ref2v";
  const usingStart = startUsable && Boolean(startImage?.path);
  const canRun = !!form.model && seedValid && resolutionValid && !external && !busy && !imageBusy && supportedModes.includes(testMode);
  const modeSummary = testMode === "fl2v"
    ? (usingStart ? "Selected start image & generated last frame" : "Generated first & last frames")
    : testMode === "ref2v" ? "One generated reference image"
    : usingStart ? "Selected start image + text prompt"
    : "Text prompt (start frame when the model expects one)";
  const autoCount = profileOptions.length * Math.max(1, attentionOptions.length);
  useEffect(() => () => { uploadController.current?.abort(); }, []);
  useEffect(() => {
    if (!options.length) return;
    const current = options.find(m => m.id === form.model);
    if (current) {
      const allowedModes = current.modes?.length ? current.modes : testModes;
      const resolutionValues = current.resolutions?.map(item => item.value) || [];
      const patch: Partial<Scenario> = {};
      if (!current.attention.includes(form.attention)) patch.attention = current.attention[0] || "sdpa";
      if (!allowedModes.includes(form.mode || "ti2v")) patch.mode = allowedModes[0] || "ti2v";
      if (!form.resolution || (resolutionValues.length && !resolutionValues.includes(form.resolution))) {
        patch.resolution = current.default_resolution || resolutionValues[0] || "";
      }
      if (Object.keys(patch).length) setForm(f => ({ ...f, ...patch }));
      return;
    }
    const preferred = options.find(m => m.id === "minimax_h3_p3_dasiwa_v6_turbo_w4a8")
      || options.find(m => m.id === "minimax_h3_fasth3_omni_nvfp4")
      || options.find(m => m.available) || options[0];
    const allowedModes = preferred.modes?.length ? preferred.modes : testModes;
    const preferredResolutions = preferred.resolutions?.map(item => item.value) || [];
    setForm(f => ({ ...f, model: preferred.id,
      mode: allowedModes.includes(f.mode || "ti2v") ? (f.mode || "ti2v") : (allowedModes[0] || "ti2v"),
      resolution: f.resolution && preferredResolutions.includes(f.resolution)
        ? f.resolution : (preferred.default_resolution || preferredResolutions[0] || ""),
      attention: preferred.attention[0] || "sdpa" }));
  }, [options, form.model, form.attention, form.mode, form.resolution]);
  const choose = (index: number, id: string) => setPair(index ? [a?.id, id] : [id, b?.id]);
  const change = (patch: Partial<Scenario>) => { setForm({ ...form, ...patch }); setReview(undefined); setError(""); };
  const pickModel = (id: string) => {
    const option = options.find(m => m.id === id);
    const attention = option?.attention.includes(form.attention) ? form.attention : (option?.attention[0] || "sdpa");
    const allowedModes = option?.modes?.length ? option.modes : testModes;
    const mode = allowedModes.includes(testMode) ? testMode : (allowedModes[0] || "ti2v");
    const resolutionValues = option?.resolutions?.map(item => item.value) || [];
    const resolution = form.resolution && resolutionValues.includes(form.resolution)
      ? form.resolution : (option?.default_resolution || resolutionValues[0] || "");
    change({ model: id, attention, mode, resolution });
  };
  const uploadStartFile = async (file: File | undefined) => {
    if (!file) return;
    const check = validateMediaFile(file, "image");
    if (!check.ok) { setError(check.error || "Invalid image file."); return; }
    uploadController.current?.abort();
    const controller = new AbortController();
    uploadController.current = controller;
    setImageBusy(true); setError(""); setReview(undefined);
    try {
      const { item } = await uploadMediaFile(file, undefined, controller.signal);
      const path = String(item.path || "");
      if (!path) throw new Error("Upload response did not include a path");
      setStartImage({ path, id: item.id ? String(item.id) : undefined, name: String(item.name || file.name) });
    } catch (err) {
      if ((err as Error)?.name !== "AbortError") setError(formatApiError(err, "Could not upload the start image."));
    } finally {
      if (uploadController.current === controller) { uploadController.current = null; setImageBusy(false); }
    }
  };
  const payload = { model: form.model, mode: testMode, profile: form.profile, attention: form.attention, seed: form.seed,
    ...(resolutionValue ? { resolution: resolutionValue } : {}),
    prompt: promptValue, ...(usingStart ? { start_image: startImage?.path } : {}) };
  const action = async (kind: "preview" | "run" | "cancel" | "auto") => {
    setBusy(true); setError("");
    try {
      if (kind === "preview") setReview(await postJson<Review>("h3/tests/preview", payload, 20000));
      else {
        if (kind === "cancel" && active) {
          if (active.auto) await postJson("h3/tests/auto/cancel", {}, 15000);
          else await cancelJob(active.id);
        }
        else if (kind === "auto") await postJson("h3/tests/auto", { model: form.model, mode: testMode, seed: form.seed,
          ...(resolutionValue ? { resolution: resolutionValue } : {}),
          prompt: promptValue, ...(usingStart ? { start_image: startImage?.path } : {}) }, 60000);
        else if (kind === "run" && review) await postJson("h3/tests/run", { ...payload, approval: review.approval }, 60000);
        setReview(undefined);
        await feed.refetch();
      }
    } catch (e) { setReview(undefined); setError(formatApiError(e)); }
    finally { setBusy(false); }
  };
  return <div className="h3-tests">
    <header className="h3-line"><div><h2>Benchmark</h2><small>Video models · {completed.length} completed · {rows.filter(r => r.oom).length} OOM</small></div>
      <div><button className="btn" disabled={feed.isFetching} onClick={() => { void feed.refetch(); void models.refetch(); }}>Refresh</button>{" "}
      <button className="btn" disabled={!rows.length} onClick={() => exportRuns(rows)}>Export CSV</button></div>
    </header>
    {feed.error && <p role="alert">{formatApiError(feed.error)}</p>}
    {models.error && <p role="alert">{formatApiError(models.error)}</p>}
    {external && <div className="card h3-line h3-stream"><strong>P3 · {label(external)}</strong>
      <span>{external.latest || "Initializing"}</span>
      {sample && <span>{fmt(sample[0])} s · VRAM {sample[1]} MiB · RAM {sample[2]} MiB</span>}</div>}
    <div className="h3-layout">
      <section className="card h3-recipe">
        <h3>New test</h3>
        {selected?.kind === "h3"
          ? <p>{resolutionLabel} · 124 frames · 24 fps<br />8 steps · Euler · Shift 12 · CFG 1<br />Qwen3-VL Q2_K · INT8 VAE · No LoRA<br />{modeLabel(testMode)} · {modeSummary}</p>
          : <p>{resolutionValue ? `${resolutionLabel} · model default duration and steps` : "Model default resolution, duration and steps"}<br />{modeLabel(testMode)} · {modeSummary} · no LoRA</p>}
        <fieldset disabled={busy || !!active}>
          <label>Model<select value={form.model} disabled={!options.length} onChange={e => pickModel(e.target.value)}>
            {options.length
              ? options.map(m => <option key={m.id} value={m.id}>{m.name}{m.family ? " · " + m.family : ""}{m.available ? "" : " (not installed)"}</option>)
              : <option value={form.model}>{models.isLoading ? "Loading video models…" : "No video models found"}</option>}
          </select></label>
          <label>Test mode<select value={testMode} onChange={e => change({ mode: e.target.value })}>
            {testModes.map(m => <option key={m} value={m} disabled={!supportedModes.includes(m)}>{testModeNames[m] || modeLabel(m)}</option>)}
          </select></label>
          <label>Resolution<select value={resolutionValue} disabled={resolutionOptions.length <= 1}
            onChange={e => change({ resolution: e.target.value })}>
            {resolutionOptions.length
              ? resolutionOptions.map(item => <option key={item.value} value={item.value}>{item.label}</option>)
              : <option value={resolutionValue}>{models.isLoading ? "Loading resolutions…" : "Model default"}</option>}
          </select></label>
          <div className="h3-field">
            <span>Start image</span>
            <div className="h3-image-row" data-testid="benchmark-start-image">
              <span className="h3-image-thumb">
                {startImage?.id
                  ? <img src={apiUrl("media/" + encodeURIComponent(startImage.id) + "/thumbnail")} alt="" loading="lazy" />
                  : <span>▣</span>}
              </span>
              <span className="h3-image-name" title={startImage?.path || undefined}>
                {imageBusy ? "Uploading…" : startUsable
                  ? (startImage ? startImage.name : (testMode === "fl2v" ? "Generated first frame" : "Generated default image"))
                  : testMode === "ref2v" ? "Not used in REF2V" : "Model has no start-image input"}
              </span>
              <input ref={startFileInput} type="file" hidden accept="image/*,.gif" aria-label="Choose start image file"
                onChange={e => { const file = e.target.files?.[0]; void uploadStartFile(file); e.target.value = ""; }} />
              <button type="button" className="btn btn-xs" disabled={!startUsable || imageBusy || busy || !!active}
                onClick={() => setPickerOpen(true)}>Gallery</button>
              <button type="button" className="btn btn-xs" disabled={!startUsable || imageBusy || busy || !!active}
                onClick={() => startFileInput.current?.click()}>{startImage ? "Replace" : "Pick"}</button>
              {startImage && startUsable ? <button type="button" className="btn btn-xs" aria-label="Clear start image"
                disabled={imageBusy || busy || !!active}
                onClick={() => { setStartImage(null); setReview(undefined); }}>✕</button> : null}
            </div>
          </div>
          <label>Memory profile<select value={form.profile} onChange={e => change({ profile: Number(e.target.value) })}>
            {profileOptions.map(v => <option key={v}>{v}</option>)}</select></label>
          <label>Attention<select value={attentionOptions.includes(form.attention) ? form.attention : (attentionOptions[0] || "")}
            disabled={attentionOptions.length <= 1} onChange={e => change({ attention: e.target.value })}>
            {attentionOptions.map(k => <option key={k} value={k}>{modeName(k)}</option>)}
          </select></label>
          <label>Seed<input type="number" min="0" max="2147483647" value={Number.isFinite(form.seed) ? form.seed : ""} onChange={e => change({ seed: e.target.valueAsNumber })} /></label>
          <label>Prompt<textarea rows={7} value={promptValue} onChange={e => { setPrompt(e.target.value); setReview(undefined); setError(""); }} /></label>
        </fieldset>
        {selected && !selected.text_to_video && <small className="h3-warn">This model usually expects an image input; the benchmark supplies generated media when the model supports the selected mode.</small>}
        {form.profile === 4.5 && <small className="h3-warn">Profile 4.5 can increase RAM pinning and paging.</small>}
        {review && <div className="h3-review">
          <strong>{review.hardware.gpu}</strong>
          <span>Free RAM {review.hardware.ram_free} MiB · VRAM {review.hardware.vram_total - review.hardware.vram_used} MiB</span>
          <span>Resolution {review.resolution || resolutionValue || "model default"} · Mode {modeLabel(review.mode || testMode)} · Planner P{review.suggested} · Test P{form.profile}</span>
          <span>Target reserve {review.reserve} MiB</span>
          {review.notes.map(n => <small key={n}>{n}</small>)}
        </div>}
        {active ? <div className="h3-active">
            <a href="#/queue">{modelName(active)} · {active.resolution || resolutionValue || "default"} · {modeLabel(active.mode)} · {active.phase || active.status} · {active.progress}%</a>
            {active.auto ? <small className="h3-auto-progress">
              Auto test {Math.min(active.auto.current, active.auto.total)}/{active.auto.total}
              {active.auto.candidate ? ` · P${active.auto.candidate.profile} · ${modeName(active.auto.candidate.attention)}` : ""}
              {" · "}{active.auto.completed} finished
            </small> : null}
            <progress value={active.progress} max={100} />
            <button className="btn" disabled={busy} onClick={() => action("cancel")}>{active.auto ? "Stop auto test" : "Cancel test"}</button>
          </div>
          : <div className="h3-actions">
              <button className="btn btn-primary" disabled={!canRun}
                onClick={() => action(review ? "run" : "preview")}>{busy ? "Working…" : review ? "Run one GPU test" : "Check test settings"}</button>
              <button className="btn" disabled={!canRun} title={`Run all ${autoCount} attention × memory profile combinations sequentially`}
                onClick={() => action("auto")}>Auto test</button>
            </div>}
        {!active ? <small>Auto test runs {autoCount} combinations ({attentionOptions.length} attention × {profileOptions.length} memory profiles) one after another.</small> : null}
        {error && <p role="alert">{error}</p>}
      </section>
      {a ? <Compare runs={clips} pair={b ? [a, b] : [a]} choose={choose} /> :
        <section className="card h3-empty">{feed.isLoading ? "Loading tests…" : "Completed MP4 clips will appear here for comparison."}</section>}
    </div>
    <section className="card h3-history">
      <div className="h3-line"><h3>Run history</h3><label><input type="checkbox" checked={failed} onChange={e => setFailed(e.target.checked)} /> Include incomplete runs</label></div>
      <div className="h3-table"><table><thead><tr>{["Run", "Mode", "Resolution", "Test / Plan", "Attention", "Seed", "Status", "Time", "Preview", "fps", "VRAM", "RAM", "Swap Δ", "Compare"].map(k => <th key={k}>{k}</th>)}</tr></thead>
      <tbody>{(failed ? rows : completed).map(r => <tr key={r.id}>
        <td>{modelName(r)}<small>{r.source} · {new Date(r.stamp * 1000).toLocaleString()}</small></td>
        <td>{modeLabel(r.mode)}</td><td>{r.resolution || "—"}</td>
        <td>{r.profile} / {r.suggested ?? "—"}</td><td>{modeName(r.attention)}</td><td>{r.seed}</td>
        <td className={r.status === "completed" ? "h3-ok" : "h3-warn"}>{r.oom ? "OOM" : r.status}</td>
        <td>{fmt(r.seconds, 2)}</td><td>{fmt(r.preview, 2)}</td><td>{fmt(fps(r), 2)}</td><td>{fmt(r.vram)}</td><td>{fmt(r.ram)}</td><td>{fmt(r.swap)}</td>
        <td>{r.video && ["A", "B"].map((k, i) => <button key={k} className="btn btn-xs" aria-pressed={(i ? b : a)?.id === r.id} onClick={() => choose(i, r.id)}>{k}</button>)}</td>
      </tr>)}</tbody></table></div>
      <small>Seconds from submission · Sampled system peaks in MiB · P3 runs use a fresh process, Cockpit shares the running queue. Review playback and audio in the player.</small>
    </section>
    {pickerOpen ? <MediaPickerDialog kind="image" onSelect={(items) => {
      const item = items[0];
      if (item) { setStartImage({ path: item.path, id: item.id, name: item.name }); setReview(undefined); setError(""); }
    }} onClose={() => setPickerOpen(false)} /> : null}
  </div>;
}
