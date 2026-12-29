import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getModelDetail, getModelPreset, listModels } from "../../api/models";
import { submitJob } from "../../api/jobs";
import type { ModelMetadataRecord } from "../../api/types";
import { buildSchema, reconcileForModel, schemaInputFromDetail, cloneValue, type ParameterDescriptor } from "../parameters/schemaAdapter";
import {
  applyPresetSettings,
  prepareJobSettings,
  resetAllParameters,
  resetParameterField,
  resetParameterGroup,
  setParameterValue,
  unknownKeys,
  unsupportedKeys,
} from "../parameters/parameterState";
import { ParameterForm, type UnsupportedItem } from "../parameters/ParameterForm";
import { ModelPicker } from "./ModelPicker";
import { PromptCard } from "./PromptCard";
import { H3Planner } from "./H3Planner";
import { MediaSlotsCard } from "./MediaSlotsCard";
import { JsonEditor } from "./JsonEditor";
import { PreviewPanel } from "./PreviewPanel";
import { promptLimitForDetail } from "./modelUtils";
import { applyScenePosesToGenerateSettings, isH3Ref2vaArchitecture } from "../scene-studio/handoff";
import { detailAcceptsStartImage, posesTargetStartImage } from "../scene-studio/sceneGeneration";
import { jobSubscriptions, useJobsStore, jobsStore } from "../queue/jobsManager";
import { JobMiniCard } from "../queue/JobMonitor";
import { getPoseTargets } from "../pose-camera/availableTargets";
import { generateUiStore, useGenerateUiStore } from "./generateUiStore";
import { addSlotPaths, setSlotPaths } from "../parameters/mediaRoles";
import { queryClient } from "../../app/providers";
import { ConfirmDialog } from "../../components/ModalDialog";
import { FirstRunHint } from "../../components/FirstRunHint";
import { formatApiError, formatCount, settingsEqual } from "../../utils/format";
import "./generate.css";

// Lazy chunk keeps three.js + R3F out of the cold-start Generate bundle.
const PoseCameraModal = lazy(() =>
  import("../pose-camera/PoseCameraModal").then((module) => ({ default: module.PoseCameraModal })),
);

const MODEL_STORAGE_KEY = "studio.generate.modelType";

interface NoticeBanner {
  title: string;
  text: string;
  revertSnapshot?: Record<string, unknown>;
  droppableConflicts?: string[];
}

export function GenerateView() {
  const modelsQuery = useQuery({
    queryKey: ["models", "list", "availability"],
    queryFn: () => listModels({ limit: 500, availability: true }),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const models: ModelMetadataRecord[] = useMemo(
    () => (Array.isArray(modelsQuery.data) ? modelsQuery.data : []),
    [modelsQuery.data],
  );

  const selectedModel = useGenerateUiStore((s) => s.selectedModel);
  const setSelectedModel = useCallback((mt: string | null) => generateUiStore.getState().setSelectedModel(mt), []);
  const pendingAttachments = useGenerateUiStore((s) => s.pendingAttachments);
  const pendingSceneHandoff = useGenerateUiStore((s) => s.pendingSceneHandoff);
  const drafts = useGenerateUiStore((s) => s.drafts);
  const draft = selectedModel ? drafts[selectedModel] ?? null : null;

  useEffect(() => {
    if (selectedModel || models.length === 0) return;
    const types = new Set(models.map((model) => String(model.model_type || "")));
    let saved: string | null = generateUiStore.getState().draft?.modelType ?? null;
    if (!saved || !types.has(saved)) {
      try {
        saved = localStorage.getItem(MODEL_STORAGE_KEY);
      } catch {
        saved = null;
      }
    }
    if (saved && types.has(saved)) setSelectedModel(saved);
    else if (types.has("qwen_image_21_turbo_7B")) setSelectedModel("qwen_image_21_turbo_7B");
    else setSelectedModel(String(models[0].model_type || "") || null);
  }, [models, selectedModel, setSelectedModel]);

  const detailQuery = useQuery({
    queryKey: ["models", "detail", selectedModel],
    queryFn: () => getModelDetail(selectedModel!),
    enabled: Boolean(selectedModel),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const detail = detailQuery.data;

  const [settings, setSettings] = useState<Record<string, unknown>>({});
  const settingsRef = useRef(settings);
  const [resetSnapshot, setResetSnapshot] = useState<{ settings: Record<string, unknown>; source: "run" | "form" } | null>(null);
  const previewRef = useRef<HTMLElement>(null);
  const promptRef = useRef<HTMLTextAreaElement>(null);
  const updateSettings = useCallback((updater: Record<string, unknown> | ((prev: Record<string, unknown>) => Record<string, unknown>)) => {
    const prev = settingsRef.current;
    const next = typeof updater === "function" ? updater(prev) : updater;
    settingsRef.current = next;
    setResetSnapshot(null);
    setSettings(next);
  }, []);

  const schema = useMemo(() => (detail ? buildSchema(schemaInputFromDetail(detail)) : null), [detail]);
  const defaults = useMemo<Record<string, unknown>>(() => {
    if (!detail) return {};
    return { ...cloneValue(detail.defaults || {}), model_type: selectedModel || detail.defaults?.model_type };
  }, [detail, selectedModel]);

  const loadedModelRef = useRef<string | null>(null);
  const [readyModel, setReadyModel] = useState<string | null>(null);
  const [notice, setNotice] = useState<NoticeBanner | null>(null);
  const [presetId, setPresetId] = useState("");
  const [presetBusy, setPresetBusy] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [draftRestored, setDraftRestored] = useState(false);
  const [discardOpen, setDiscardOpen] = useState(false);
  const [poseModal, setPoseModal] = useState<{ open: boolean; targetKey?: string }>({ open: false });

  // Initialize or reconcile settings when a new model detail arrives.
  useEffect(() => {
    if (!detail || !schema || !selectedModel) return;
    if (loadedModelRef.current === selectedModel) return;
    loadedModelRef.current = selectedModel;
    const savedDraft = generateUiStore.getState().drafts[selectedModel] ?? null;
    const restoringDraft = Boolean(
      savedDraft
      && savedDraft.modelType === selectedModel
      && savedDraft.settings
      && Object.keys(savedDraft.settings).length > 0,
    );
    const previous = restoringDraft ? savedDraft!.settings : settingsRef.current;
    const hasPrevious = Object.keys(previous).length > 0;
    const reconciled = hasPrevious
      ? reconcileForModel(previous, schema, defaults)
      : { settings: cloneValue(defaults), conflicts: [] as string[] };
    reconciled.settings.model_type = selectedModel;
    updateSettings(reconciled.settings);
    setReadyModel(selectedModel);
    setPresetId(restoringDraft ? savedDraft!.presetId : "");
    setSubmitError("");
    const restoredWithEdits = restoringDraft && !settingsEqual(reconciled.settings, defaults);
    setDraftRestored(restoredWithEdits);
    if (restoredWithEdits) {
      const conflictText = reconciled.conflicts.length > 0
        ? ` Settings this model does not declare were kept: ${reconciled.conflicts.slice(0, 8).join(", ")}${reconciled.conflicts.length > 8 ? "…" : ""}.`
        : "";
      setNotice({
        title: "Draft restored",
        text: `Your previous settings for this model were restored from this tab's draft.${conflictText}`,
        droppableConflicts: reconciled.conflicts.length > 0 ? reconciled.conflicts : undefined,
      });
    } else if (reconciled.conflicts.length > 0) {
      setNotice({
        title: "Settings carried over from the previous model",
        text: `${reconciled.conflicts.slice(0, 8).join(", ")}${reconciled.conflicts.length > 8 ? "…" : ""} — kept in settings so nothing is lost. This model does not declare them.`,
        droppableConflicts: reconciled.conflicts,
      });
    } else {
      setNotice(null);
    }
  }, [detail, schema, selectedModel, defaults, updateSettings]);

  // Keep the current model settings as a local draft for this browser tab.
  useEffect(() => {
    if (!selectedModel || readyModel !== selectedModel) return;
    generateUiStore.getState().saveDraft({
      modelType: selectedModel,
      settings: settingsRef.current,
      presetId,
    });
  }, [selectedModel, readyModel, settings, presetId]);

  const isDraftDirty = useMemo(
    () => Boolean(schema) && readyModel === selectedModel && !settingsEqual(settings, defaults),
    [schema, readyModel, selectedModel, settings, defaults],
  );

  useEffect(() => {
    if (!isDraftDirty || submitting) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [isDraftDirty, submitting]);

  const handleSelectModel = (modelType: string) => {
    if (modelType === selectedModel) return;
    setSelectedModel(modelType); // generateUiStore.setSelectedModel persists studio.generate.modelType
  };

  // Consume media sent from Media Center / Lightbox into attachment slots.
  useEffect(() => {
    if (!pendingAttachments.length || readyModel !== selectedModel || !selectedModel) return;
    generateUiStore.getState().clearPendingAttachments();
    updateSettings((prev) => {
      let next = prev;
      for (const item of pendingAttachments) {
        next = addSlotPaths(next, item.key, [item.path]);
      }
      return next;
    });
    jobsStore.getState().pushToast("info", `Attached ${formatCount(pendingAttachments.length, "file")} to media slots`);
  }, [pendingAttachments, readyModel, selectedModel, updateSettings]);

  // Consume Scene Studio prompt, ordered reference images and pose maps atomically.
  useEffect(() => {
    if (!pendingSceneHandoff || readyModel !== selectedModel || !selectedModel) return;
    generateUiStore.getState().clearSceneHandoff();
    const rawPoses = pendingSceneHandoff.poses?.length
      ? pendingSceneHandoff.poses
      : pendingSceneHandoff.pose
        ? [pendingSceneHandoff.pose]
        : [];
    const targets = detail ? getPoseTargets(detail) : [];
    const matchesTarget = (pose: (typeof rawPoses)[number]) => Boolean(
      pose
      && pose.path
      && (!pose.modelType || pose.modelType === selectedModel)
      && (targets.some((target) => target.target_key === pose.targetKey)
        || targets.some((target) => target.applyMode === pose.applyMode)),
    );
    const handoffPoses = rawPoses.filter(matchesTarget);
    const startImage = typeof pendingSceneHandoff.startImage === "string"
      ? pendingSceneHandoff.startImage.trim()
      : "";
    const startAccepted = Boolean(startImage) && detailAcceptsStartImage(detail);
    const startConflictPoses = startAccepted
      ? handoffPoses.filter((pose) => posesTargetStartImage(detail, [pose]))
      : [];
    const applicablePoses = startConflictPoses.length > 0
      ? handoffPoses.filter((pose) => !startConflictPoses.includes(pose))
      : handoffPoses;
    const matchedCount = applicablePoses.length;
    const droppedPoseCount = rawPoses.length - handoffPoses.length;
    updateSettings((prev) => {
      let next: Record<string, unknown> = { ...prev, prompt: pendingSceneHandoff.prompt };
      if (pendingSceneHandoff.imageRefs.length > 0) {
        next = setSlotPaths(next, "image_refs", pendingSceneHandoff.imageRefs);
      }
      if (startAccepted) {
        next = setSlotPaths(next, "image_start", [startImage]);
      }
      if (matchedCount > 0) {
        next = applyScenePosesToGenerateSettings(next, targets, applicablePoses).settings;
      }
      return next;
    });
    const count = pendingSceneHandoff.imageRefs.length;
    jobsStore.getState().pushToast(
      "info",
      count > 0 ? `Prompt and ${formatCount(count, "reference image")} applied from Scene Studio` : "Prompt applied from Scene Studio",
    );
    if (pendingSceneHandoff.droppedRefs) {
      jobsStore.getState().pushToast(
        "info",
        "Reference images were not transferred: the target model does not accept reference images.",
      );
    }
    if (startAccepted) {
      jobsStore.getState().pushToast("info", "Start frame applied from Scene Studio");
    } else if (startImage || pendingSceneHandoff.droppedStartImage) {
      jobsStore.getState().pushToast(
        "info",
        "Start frame was not transferred: the target model does not accept a start frame.",
      );
    }
    if (startConflictPoses.length > 0) {
      jobsStore.getState().pushToast(
        "info",
        startConflictPoses.length === 1
          ? "The pose control map targeting the start frame was skipped: the start frame takes priority."
          : `${formatCount(startConflictPoses.length, "pose control map")} targeting the start frame were skipped: the start frame takes priority.`,
      );
    }
    if (matchedCount > 0) {
      jobsStore.getState().pushToast(
        "info",
        matchedCount > 1
          ? `${formatCount(matchedCount, "pose control map")} applied from Scene Studio`
          : "Pose control map applied from Scene Studio",
      );
    }
    if (droppedPoseCount > 0) {
      jobsStore.getState().pushToast(
        "info",
        droppedPoseCount === 1
          ? "A pose control map was not transferred: the target model does not support this pose target."
          : `${formatCount(droppedPoseCount, "pose control map")} were not transferred: the target model does not support these pose targets.`,
      );
    }
  }, [pendingSceneHandoff, readyModel, selectedModel, detail, updateSettings]);

  const handleFieldChange = useCallback((descriptor: ParameterDescriptor, nextValue: unknown) => {
    updateSettings((prev) => setParameterValue(prev, descriptor, nextValue));
  }, [updateSettings]);

  const handleResetField = useCallback((descriptor: ParameterDescriptor) => {
    updateSettings((prev) => resetParameterField(prev, defaults, descriptor));
  }, [updateSettings, defaults]);

  const handleResetGroup = useCallback((groupId: string) => {
    if (!schema) return;
    updateSettings((prev) => resetParameterGroup(prev, defaults, schema.params, groupId));
  }, [schema, defaults, updateSettings]);

  const handleResetAll = useCallback((source: "run" | "form") => {
    if (!schema) return;
    const before = cloneValue(settingsRef.current);
    updateSettings((prev) => resetAllParameters(prev, defaults, schema));
    setResetSnapshot({ settings: before, source });
    setNotice(null);
  }, [schema, defaults, updateSettings]);

  const dropTokens = (tokens: string[]) => {
    if (!tokens.length) return;
    updateSettings((prev) => {
      const next = { ...prev };
      const customDeletes: string[] = [];
      for (const token of tokens) {
        if (token.startsWith("custom_settings.")) {
          customDeletes.push(token.slice("custom_settings.".length));
        } else {
          delete next[token];
        }
      }
      if (customDeletes.length && next.custom_settings && typeof next.custom_settings === "object") {
        const cs = { ...(next.custom_settings as Record<string, unknown>) };
        for (const key of customDeletes) delete cs[key];
        if (Object.keys(cs).length) next.custom_settings = cs;
        else delete next.custom_settings;
      }
      return next;
    });
    setNotice((current) => (current?.droppableConflicts ? null : current));
  };

  const unsupportedTokens = useMemo(
    () => (schema ? unsupportedKeys(settings, defaults, schema) : []),
    [schema, settings, defaults],
  );
  const unsupportedItems: UnsupportedItem[] = useMemo(() => {
    return unsupportedTokens.map((token) => {
      const value = token.startsWith("custom_settings.")
        ? (settings.custom_settings as Record<string, unknown> | undefined)?.[token.slice(16)]
        : settings[token];
      return { token, label: token, value };
    });
  }, [unsupportedTokens, settings]);
  const unknown = useMemo(() => (schema ? unknownKeys(settings, defaults, schema) : []), [schema, settings, defaults]);

  const presets = detail?.presets && Array.isArray(detail.presets.settings) ? detail.presets.settings : [];
  const pendingPresetId = useGenerateUiStore((s) => s.pendingPresetId);
  const applyPresetById = async (id: string) => {
    if (!selectedModel || !id || !schema || presetBusy) return;
    setPresetBusy(true);
    try {
      const presetSettings = await getModelPreset(selectedModel, id);
      const before = settingsRef.current;
      const { settings: next, changedKeys } = applyPresetSettings(before, presetSettings, defaults, schema);
      updateSettings(next);
      const preview = changedKeys.slice(0, 8).join(", ");
      setNotice({
        title: `Preset applied · ${formatCount(changedKeys.length, "parameter")} updated`,
        text: `${preview || "Applied preset values"}${changedKeys.length > 8 ? "…" : ""}. Your other edits were kept.`,
        revertSnapshot: before,
      });
    } catch (err) {
      jobsStore.getState().pushToast("error", `Preset failed: ${formatApiError(err, "Could not load this preset.")}`);
    } finally {
      setPresetBusy(false);
    }
  };
  const loadPreset = () => applyPresetById(presetId);

  useEffect(() => {
    if (!pendingPresetId) return;
    if (!detail || !schema || selectedModel !== readyModel) return;
    const entry = presets.find((p) => p.id === pendingPresetId);
    generateUiStore.getState().setPendingPresetId(null);
    if (!entry) return;
    setPresetId(pendingPresetId);
    void applyPresetById(pendingPresetId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingPresetId, detail, schema, selectedModel, readyModel]);

  const doSubmit = async (approval?: string) => {
    if (!selectedModel || !detail || readyModel !== selectedModel || submitting) return;
    setSubmitting(true);
    setSubmitError("");
    try {
      const payload = prepareJobSettings(settingsRef.current, selectedModel);
      if (approval) payload._cockpit_h3 = approval;
      const result = await submitJob(payload);
      if (!result?.job_id) throw new Error("The server did not return a job id.");
      jobSubscriptions.startTracked(result.job_id, selectedModel);
      setNotice(null);
    } catch (err) {
      const message = formatApiError(err, "Could not start the job.");
      setSubmitError(message);
      jobsStore.getState().pushToast("error", `Could not start the job: ${message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const discardDraftEdits = () => {
    setDiscardOpen(false);
    handleResetAll("form");
    setDraftRestored(false);
    setNotice(null);
  };

  const canRun = Boolean(detail && schema && readyModel === selectedModel && !submitting);
  const jobs = useJobsStore((state) => state.jobs);
  const order = useJobsStore((state) => state.order);
  const recentJobs = order.slice(0, 3).map((id) => jobs[id]).filter(Boolean);
  const undoReset = resetSnapshot && (
    <div className="reset-undo" role="status">
      Defaults restored
      <button type="button" className="btn btn-quiet" onClick={() => updateSettings(resetSnapshot.settings)}>Undo reset</button>
    </div>
  );

  return (
    <div className="gen-page" data-testid="generate-view">
      <div className="gen-page-head">
        <div>
          <h2>Generate</h2>
          <p className="muted">Choose a model, enter a prompt and adjust the settings before running a job.</p>
        </div>
      </div>

      <FirstRunHint id="generate" title="First time in Generate?">
        Pick a model, type a prompt, then press Run. Edits stay as a draft in this tab; use Help &amp; shortcuts or
        Ctrl+K to find screens and actions.
      </FirstRunHint>

      <div className="gen-layout">
        <div className="gen-col gen-col-left">
          <div className="model-section-wrap">
            <ModelPicker
              models={models}
              selectedModel={selectedModel}
              loading={modelsQuery.isLoading}
              onSelect={handleSelectModel}
            />
            {modelsQuery.error ? (
              <p className="error-text model-list-error">Could not load models: {formatApiError(modelsQuery.error)}</p>
            ) : null}
          </div>

          <section className="card run-card">
            <div className="run-actions">
              <button
                type="button"
                className="btn btn-primary run-main-btn"
                disabled={!canRun}
                onClick={() => { void doSubmit(); }}
                data-testid="generate-run"
              >
                {submitting ? "Starting…" : "Run"}
              </button>
              {detail ? (
                <button type="button" className="btn btn-quiet gen-jump" onClick={() => previewRef.current?.focus()}>
                  View results
                </button>
              ) : null}
            </div>
            {resetSnapshot?.source === "run" && undoReset}
            <div className="run-status-row">
              <div className="run-status muted" data-testid="generate-status">
                {detailQuery.isLoading
                  ? "Loading model settings…"
                  : submitError
                    ? <span className="error-text" role="alert" data-testid="submit-error">{submitError}</span>
                    : readyModel === selectedModel && selectedModel
                      ? "Settings ready"
                      : "Select a model to load defaults"}
              </div>
              {readyModel === selectedModel && selectedModel ? (
                <span className="draft-state" data-testid="generate-draft-state" data-dirty={isDraftDirty ? "true" : "false"}>
                  {draftRestored && isDraftDirty ? "Draft restored · " : ""}
                  {isDraftDirty
                    ? `Unsaved changes · saved locally${draft ? ` ${new Date(draft.updatedAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}`
                    : "No pending edits"}
                  {isDraftDirty ? (
                    <button type="button" className="btn btn-xs btn-quiet" onClick={() => setDiscardOpen(true)}>
                      Discard edits
                    </button>
                  ) : null}
                </span>
              ) : null}
            </div>
          </section>

          {detail ? (
            <>
              {selectedModel && detail.model?.architecture === "minimax_h3_ref2va_pruned" &&
                <H3Planner key={selectedModel} model={selectedModel} settings={settings} disabled={!canRun}
                  run={(approval) => { void doSubmit(approval); }} />}
              <PromptCard
                  promptRef={promptRef}
                  prompt={String(settings.prompt ?? "")}
                  negativePrompt={String(settings.negative_prompt ?? "")}
                  promptLimit={promptLimitForDetail(detail)}
                  onPromptChange={(value) => updateSettings((prev) => ({ ...prev, prompt: value }))}
                  onNegativeChange={(value) => updateSettings((prev) => ({ ...prev, negative_prompt: value }))}
                  onToast={(message, isError) => jobsStore.getState().pushToast(isError ? "error" : "info", message)}
                  onOpenSceneStudio={isH3Ref2vaArchitecture(detail.model?.architecture)
                    ? () => { window.location.hash = "#/scene-studio"; }
                    : undefined}
              />

              <section className="card preset-card">
                <h3>Presets & profiles</h3>
                <div className="preset-row">
                  <select
                    className="pf-select"
                    value={presetId}
                    disabled={!presets.length}
                    onChange={(event) => setPresetId(event.target.value)}
                    aria-label="Model preset"
                    data-testid="preset-select"
                  >
                    <option value="">{presets.length ? "Choose a preset…" : "No presets available"}</option>
                    {presets.map((entry) => (
                      <option key={entry.id} value={entry.id}>
                        {entry.type || "setting"} · {String(entry.name || entry.id.split("/").pop() || entry.id)}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    className="btn btn-quiet"
                    disabled={!presetId || presetBusy}
                    onClick={() => { void loadPreset(); }}
                    data-testid="load-preset"
                  >
                    {presetBusy ? "Loading…" : "Load preset"}
                  </button>
                </div>
              </section>

              <MediaSlotsCard
                detail={detail}
                settings={settings}
                onChange={(next) => updateSettings(next)}
                onToast={(message, isError) => jobsStore.getState().pushToast(isError ? "error" : "info", message)}
                onOpenPose={getPoseTargets(detail).length > 0 ? (targetKey) => setPoseModal({ open: true, targetKey: targetKey || undefined }) : undefined}
              />
            </>
          ) : null}
        </div>

        <div className="gen-col gen-col-mid">
          {notice ? (
            <div className="gen-notice card" role="status" data-testid="generate-notice">
              <div className="gen-notice-body">
                <strong>{notice.title}</strong>
                <p className="muted">{notice.text}</p>
              </div>
              <div className="gen-notice-actions">
                {notice.revertSnapshot ? (
                  <button type="button" className="btn btn-xs" onClick={() => { updateSettings(cloneValue(notice.revertSnapshot!)); setNotice(null); }}>
                    Undo
                  </button>
                ) : null}
                {notice.droppableConflicts ? (
                  <button type="button" className="btn btn-xs" onClick={() => dropTokens(notice.droppableConflicts!)}>
                    Drop unsupported
                  </button>
                ) : null}
                <button type="button" className="btn btn-xs btn-quiet" onClick={() => setNotice(null)}>Dismiss</button>
              </div>
            </div>
          ) : null}

          <section className="card inspector-card">
            <h3>Parameters</h3>
            {detail && schema && readyModel === selectedModel ? (
              <ParameterForm
                schema={schema}
                settings={settings}
                defaults={defaults}
                onChange={handleFieldChange}
                onResetField={handleResetField}
                onResetGroup={handleResetGroup}
                onResetAll={() => handleResetAll("form")}
                unsupportedItems={unsupportedItems}
                onDropUnsupported={(token) => dropTokens([token])}
                showHeader={false}
                showGroupControls
              />
            ) : detailQuery.error ? (
              <p className="error-text" role="alert">
                Could not load this model: {formatApiError(detailQuery.error)}
              </p>
            ) : (
              <p className="muted">Loading parameters…</p>
            )}
            <div className="inspector-footer">
              {resetSnapshot?.source === "form" && undoReset}
              <button type="button" className="btn btn-quiet" onClick={() => handleResetAll("form")} disabled={!schema}>Reset all to defaults</button>
              {schema ? <span className="muted pf-summary">{formatCount(schema.params.length, "parameter")}</span> : null}
            </div>
          </section>

          {readyModel === selectedModel ? (
            <JsonEditor
              settings={settings}
              modelType={selectedModel || ""}
              unknownKeys={unknown}
              onApply={(next) => updateSettings({ ...next, model_type: selectedModel || next.model_type })}
            />
          ) : null}
        </div>

        <div className="gen-col gen-col-right">
          <section className="card queue-mini-panel" data-testid="generate-active-jobs">
            <div className="queue-mini-head">
              <h3>Queue monitor</h3>
              <a className="link" href="#/queue">Open Queue →</a>
            </div>
            {recentJobs.length === 0 ? (
              <p className="muted queue-mini-empty">No jobs yet in this tab. Progress appears here while a job runs.</p>
            ) : (
              <div className="queue-mini-list">
                {recentJobs.map((job) => <JobMiniCard key={job.id} job={job} />)}
              </div>
            )}
          </section>
          {detail && <button type="button" className="btn btn-quiet gen-jump" onClick={() => promptRef.current?.focus()}>
            Back to prompt
          </button>}
          <PreviewPanel panelRef={previewRef} />
        </div>
      </div>

      {poseModal.open && detail && selectedModel ? (
        <Suspense fallback={<div className="pose-modal-backdrop"><div className="card pose-loading">Loading 3D engine…</div></div>}>
          <PoseCameraModal
            modelType={selectedModel}
            detail={detail}
            settings={settings}
            resolution={String(settings.resolution || detail.defaults?.resolution || "1024x1024")}
            initialTargetKey={poseModal.targetKey}
            mode="settings"
            onApplySettings={(next) => {
              updateSettings(next);
              void queryClient.invalidateQueries({ queryKey: ["media", "preview"] });
            }}
            onClose={() => setPoseModal({ open: false })}
            onToast={(message, isError) => jobsStore.getState().pushToast(isError ? "error" : "info", message)}
          />
        </Suspense>
      ) : null}
      {discardOpen ? (
        <ConfirmDialog
          title="Discard draft edits?"
          description={<p>This resets every setting for this model to its defaults. You can undo the reset right afterwards.</p>}
          confirmLabel="Discard edits"
          danger
          onConfirm={discardDraftEdits}
          onCancel={() => setDiscardOpen(false)}
        />
      ) : null}
    </div>
  );
}
