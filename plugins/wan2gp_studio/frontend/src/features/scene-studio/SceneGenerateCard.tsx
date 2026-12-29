import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getModelDetail } from "../../api/models";
import { submitJob } from "../../api/jobs";
import type { ModelMetadataRecord } from "../../api/types";
import { formatApiError } from "../../utils/format";
import { jobSubscriptions, jobsStore, useJobsStore } from "../queue/jobsManager";
import { normalizeScenePrompt } from "./handoff";
import { normalizeScenePosePair } from "./pose";
import { sceneText, type SceneLang } from "./sceneI18n";
import {
  buildSceneGenerationPayload,
  detailAcceptsReferenceImages,
  detailAcceptsStartImage,
  detailSupportsScenePoses,
  isSceneImagePath,
  lowestSceneResolution,
  modelOutputKind,
  pickLightSceneModel,
  posesTargetStartImage,
  sceneResolutionChoices,
  sceneStrengthControls,
  type SceneOutputKind,
  type SceneStrengthSetting,
} from "./sceneGeneration";
import type { SceneGenerationResult, ScenePoseState, SceneReference } from "./types";

interface SceneGenerateCardProps {
  lang: SceneLang;
  models: ModelMetadataRecord[];
  prompt: string;
  refs: SceneReference[];
  startImage?: string;
  pose: ScenePoseState | null;
  extraPoses?: ScenePoseState[];
  defaultModelType?: string;
  disabled?: boolean;
  result?: SceneGenerationResult | null;
  onResultChange?: (result: SceneGenerationResult) => void;
  onUseAsReference?: (path: string) => void;
  onUseAsStartFrame?: (path: string) => void;
  onClearStartImage?: () => void;
}

export function SceneGenerateCard({
  lang,
  models,
  prompt,
  refs,
  startImage = "",
  pose,
  extraPoses = [],
  defaultModelType,
  disabled = false,
  result = null,
  onResultChange,
  onUseAsReference,
  onUseAsStartFrame,
  onClearStartImage,
}: SceneGenerateCardProps) {
  const t = (key: Parameters<typeof sceneText>[1], vars?: Record<string, string | number>) => sceneText(lang, key, vars);
  const [kind, setKind] = useState<SceneOutputKind>("video");
  const [kindTouched, setKindTouched] = useState(false);
  const [draftMode, setDraftMode] = useState(false);
  const [selectedModel, setSelectedModel] = useState("");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");
  const [lastJobId, setLastJobId] = useState<string | null>(null);
  const submittedMetaRef = useRef<{ jobId: string; modelType: string; modelName: string; kind: SceneOutputKind } | null>(null);

  const kindModels = useMemo(
    () => models.filter((model) => {
      const modelType = String(model.model_type || "");
      return Boolean(modelType) && modelOutputKind(model) === kind;
    }),
    [models, kind],
  );

  useEffect(() => {
    if (kindTouched || models.length === 0) return;
    const preferred = defaultModelType
      ? models.find((model) => String(model.model_type || "") === defaultModelType)
      : undefined;
    const preferredKind = preferred ? modelOutputKind(preferred) : "other";
    if (preferredKind === "image" || preferredKind === "video") {
      setKind(preferredKind);
      return;
    }
    const hasVideo = models.some((model) => modelOutputKind(model) === "video");
    const hasImage = models.some((model) => modelOutputKind(model) === "image");
    if (!hasVideo && hasImage) setKind("image");
  }, [models, defaultModelType, kindTouched]);

  useEffect(() => {
    if (kindModels.some((model) => String(model.model_type || "") === selectedModel)) return;
    const preferred = defaultModelType && kindModels.some((model) => String(model.model_type || "") === defaultModelType)
      ? defaultModelType
      : String(kindModels[0]?.model_type || "");
    setSelectedModel(preferred);
  }, [kindModels, selectedModel, defaultModelType]);

  useEffect(() => {
    if (!draftMode || kindModels.length === 0) return;
    const light = pickLightSceneModel(kindModels);
    if (light) setSelectedModel(light);
  }, [draftMode, kindModels]);

  const detailQuery = useQuery({
    queryKey: ["models", "detail", selectedModel],
    queryFn: () => getModelDetail(selectedModel),
    enabled: Boolean(selectedModel),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const detail = detailQuery.data;
  const selectedModelInfo = kindModels.find((model) => String(model.model_type || "") === selectedModel) ?? null;
  const selectedModelName = String(selectedModelInfo?.name || selectedModel || "");

  const poses = useMemo(() => {
    const normalized = normalizeScenePosePair(pose, extraPoses);
    return normalized.pose ? [normalized.pose, ...normalized.extraPoses] : [];
  }, [pose, extraPoses]);
  const strengthControls = useMemo(() => sceneStrengthControls(detail), [detail]);
  const [strengthValues, setStrengthValues] = useState<Record<string, string>>({});
  useEffect(() => {
    if (!detail || strengthControls.length === 0) {
      setStrengthValues({});
      return;
    }
    setStrengthValues((current) => {
      const next: Record<string, string> = {};
      for (const control of strengthControls) {
        const existing = current[control.key];
        const parsedExisting = existing !== undefined && existing.trim() !== "" ? Number(existing) : Number.NaN;
        next[control.key] = Number.isFinite(parsedExisting) ? existing : String(control.defaultValue);
      }
      return next;
    });
  }, [selectedModel, detail, strengthControls]);
  const resolutionChoices = useMemo(() => sceneResolutionChoices(detail), [detail]);
  const [resolution, setResolution] = useState("");
  useEffect(() => {
    if (!detail) return;
    const choices = sceneResolutionChoices(detail);
    if (choices.length === 0) {
      setResolution("");
      return;
    }
    setResolution((current) => {
      if (draftMode) {
        const lowest = lowestSceneResolution(choices);
        if (lowest) return lowest;
      }
      if (current && choices.includes(current)) return current;
      const fallback = String((detail.defaults as Record<string, unknown> | undefined)?.resolution || "");
      return choices.includes(fallback) ? fallback : choices[0];
    });
  }, [selectedModel, detail, draftMode]);
  const hasPrompt = Boolean(normalizeScenePrompt(prompt));
  const hasRefs = refs.some((item) => item.path.trim());
  const refsAccepted = !detail || !hasRefs || detailAcceptsReferenceImages(detail);
  const startAccepted = !detail || !startImage || detailAcceptsStartImage(detail);
  const startPoseConflict = Boolean(
    detail && startImage && detailAcceptsStartImage(detail) && posesTargetStartImage(detail, poses),
  );
  const poseSupported = !detail || detailSupportsScenePoses(detail, poses);
  const canRun = Boolean(
    hasPrompt
    && selectedModel
    && detail
    && !detailQuery.isLoading
    && !starting
    && !disabled,
  );

  const lastJob = useJobsStore((state) => (lastJobId ? state.jobs[lastJobId] : undefined));

  useEffect(() => {
    if (!lastJob || lastJob.status !== "completed" || !onResultChange) return;
    const path = lastJob.generatedFiles.find((item) => typeof item === "string" && item.trim());
    if (!path) return;
    if (result && result.jobId === lastJob.id && result.path === path) return;
    const meta = submittedMetaRef.current && submittedMetaRef.current.jobId === lastJob.id
      ? submittedMetaRef.current
      : { jobId: lastJob.id, modelType: lastJob.modelType || selectedModel, modelName: selectedModelName, kind };
    onResultChange({
      jobId: lastJob.id,
      modelType: meta.modelType,
      modelName: meta.modelName,
      kind: meta.kind,
      path,
      at: Date.now(),
    });
  }, [lastJob, result, onResultChange, selectedModel, selectedModelName, kind]);

  const runGeneration = async () => {
    if (starting || disabled) return;
    if (!normalizeScenePrompt(prompt)) {
      jobsStore.getState().pushToast("error", t("generateNowEmptyPrompt"));
      return;
    }
    if (!detail || !selectedModel) return;
    const strengthPayload: Partial<Record<SceneStrengthSetting, number>> = {};
    for (const control of strengthControls) {
      const raw = strengthValues[control.key];
      const parsed = raw !== undefined && raw.trim() !== "" ? Number(raw) : Number.NaN;
      if (Number.isFinite(parsed)) strengthPayload[control.key] = parsed;
    }
    const built = buildSceneGenerationPayload({
      detail,
      modelType: selectedModel,
      prompt,
      refs,
      startImage,
      pose,
      extraPoses,
      strengthValues: strengthPayload,
      resolution: resolution || null,
    });
    if (!built) {
      jobsStore.getState().pushToast("error", t("generateNowEmptyPrompt"));
      return;
    }
    setStarting(true);
    setError("");
    try {
      const result = await submitJob(built.payload);
      if (!result?.job_id) throw new Error("The server did not return a job id.");
      jobSubscriptions.startTracked(result.job_id, selectedModel);
      submittedMetaRef.current = { jobId: result.job_id, modelType: selectedModel, modelName: selectedModelName, kind };
      setLastJobId(result.job_id);
      jobsStore.getState().pushToast("success", t("generateNowStarted", { model: selectedModelName }));
      if (built.droppedRefs) jobsStore.getState().pushToast("info", t("generateNowRefsDropped"));
      if (built.droppedStartImage) jobsStore.getState().pushToast("info", t("generateNowStartDropped"));
      if (built.startPoseConflict) {
        jobsStore.getState().pushToast("info", t("generateNowStartPoseConflict"));
      } else if (built.droppedPose) {
        jobsStore.getState().pushToast("info", t("generateNowPoseDropped"));
      }
    } catch (err) {
      const message = formatApiError(err, t("generateNowFailed"));
      setError(message);
      jobsStore.getState().pushToast("error", message);
    } finally {
      setStarting(false);
    }
  };

  const chooseKind = (next: SceneOutputKind) => {
    setKindTouched(true);
    setKind(next);
    setError("");
  };

  return (
    <section className="card scene-generate-card" data-testid="scene-studio-generate">
      <div className="scene-refs-head">
        <div>
          <h3>{t("generateNowTitle")}</h3>
          <p className="muted scene-refs-hint">{t("generateNowHint")}</p>
        </div>
      </div>
      <div className="scene-generate-kind" role="group" aria-label={t("generateNowTitle")}>
        {(["image", "video"] as const).map((option) => (
          <button
            key={option}
            type="button"
            className={`btn btn-xs ${kind === option ? "btn-primary" : "btn-quiet"}`}
            aria-pressed={kind === option}
            data-testid={`scene-studio-gen-kind-${option}`}
            disabled={starting || disabled}
            onClick={() => chooseKind(option)}
          >
            {option === "image" ? t("generateNowImage") : t("generateNowVideo")}
          </button>
        ))}
      </div>
      <div className="scene-generate-draft">
        <label className="flag">
          <input
            type="checkbox"
            data-testid="scene-studio-gen-draft"
            checked={draftMode}
            disabled={starting || disabled}
            onChange={(event) => setDraftMode(event.target.checked)}
          />
          {" "}{t("generateNowDraft")}
        </label>
        <span className="muted scene-refs-hint">{t("generateNowDraftHint")}</span>
      </div>
      {kindModels.length === 0 ? (
        <p className="muted scene-refs-warning" data-testid="scene-studio-gen-empty">
          {t("generateNowNoModels")}
        </p>
      ) : (
        <div className="scene-generate-field">
          <label className="cap" htmlFor="scene-gen-model">{t("generateNowModel")}</label>
          <select
            id="scene-gen-model"
            data-testid="scene-studio-gen-model"
            value={selectedModel}
            disabled={starting || disabled}
            onChange={(event) => {
              setSelectedModel(event.target.value);
              setError("");
            }}
          >
            {kindModels.map((model) => {
              const modelType = String(model.model_type || "");
              return (
                <option key={modelType} value={modelType}>
                  {String(model.name || modelType)}
                </option>
              );
            })}
          </select>
        </div>
      )}
      {detailQuery.isError && (
        <p className="error-text" role="alert" data-testid="scene-studio-gen-detail-error">
          {formatApiError(detailQuery.error, t("generateNowFailed"))}
        </p>
      )}
      {detail && poses.length > 0 && strengthControls.map((control, index) => {
        const isPrimary = index === 0;
        const inputId = isPrimary ? "scene-gen-strength" : `scene-gen-strength-${control.key}`;
        const label = strengthControls.length > 1 ? control.label : t("generateNowStrength");
        return (
          <div
            key={control.key}
            className="scene-generate-field"
            data-testid={isPrimary ? "scene-studio-gen-strength" : `scene-studio-gen-strength-${control.key}`}
          >
            <label className="cap" htmlFor={inputId}>{label}</label>
            <input
              id={inputId}
              type="number"
              min={control.min}
              max={control.max}
              step={control.step}
              value={strengthValues[control.key] ?? ""}
              data-testid={isPrimary ? "scene-studio-gen-strength-input" : `scene-studio-gen-strength-${control.key}-input`}
              disabled={starting || disabled}
              onChange={(event) => {
                const value = event.target.value;
                setStrengthValues((current) => ({ ...current, [control.key]: value }));
                setError("");
              }}
            />
            {index === strengthControls.length - 1 && (
              <span className="muted scene-refs-hint">{t("generateNowStrengthHint")}</span>
            )}
          </div>
        );
      })}
      {detail && resolutionChoices.length > 1 && (
        <div className="scene-generate-field" data-testid="scene-studio-gen-resolution">
          <label className="cap" htmlFor="scene-gen-resolution">{t("generateNowResolution")}</label>
          <select
            id="scene-gen-resolution"
            data-testid="scene-studio-gen-resolution-select"
            value={resolution}
            disabled={starting || disabled}
            onChange={(event) => {
              setResolution(event.target.value);
              setError("");
            }}
          >
            {resolutionChoices.map((choice) => (
              <option key={choice} value={choice}>{choice}</option>
            ))}
          </select>
          <span className="muted scene-refs-hint">{t("generateNowResolutionHint")}</span>
        </div>
      )}
      {startImage && (
        <div className="scene-start-frame-row" data-testid="scene-studio-gen-start-frame" data-start-path={startImage}>
          <span className="cap scene-ref-badge">{t("startFrameBadge")}</span>
          <div className="scene-ref-info">
            <strong title={startImage}>{startImage.split(/[\\/]/).pop() || startImage}</strong>
            <small className="muted">{t("startFrameHint")}</small>
          </div>
          {onClearStartImage && (
            <div className="scene-refs-toolbar scene-ref-actions">
              <button
                type="button"
                className="btn btn-xs btn-quiet"
                data-testid="scene-studio-gen-start-clear"
                disabled={starting || disabled}
                onClick={onClearStartImage}
              >
                {t("startFrameClear")}
              </button>
            </div>
          )}
        </div>
      )}
      {detail && !refsAccepted && (
        <p className="muted scene-refs-warning" data-testid="scene-studio-gen-refs-warning">
          {t("generateNowRefsDropped")}
        </p>
      )}
      {detail && !startAccepted && (
        <p className="muted scene-refs-warning" data-testid="scene-studio-gen-start-warning">
          {t("generateNowStartDropped")}
        </p>
      )}
      {detail && startPoseConflict && (
        <p className="muted scene-refs-warning" data-testid="scene-studio-gen-start-pose-warning">
          {t("generateNowStartPoseConflict")}
        </p>
      )}
      {detail && !poseSupported && (
        <p className="muted scene-refs-warning" data-testid="scene-studio-gen-pose-warning">
          {t("generateNowPoseDropped")}
        </p>
      )}
      {!hasPrompt && (
        <p className="muted scene-refs-hint" data-testid="scene-studio-gen-hint">
          {t("generateNowEmptyPrompt")}
        </p>
      )}
      <div className="scene-refs-toolbar">
        <button
          type="button"
          className="btn btn-primary btn-sm"
          data-testid="scene-studio-generate-run"
          disabled={!canRun}
          onClick={() => void runGeneration()}
        >
          {starting ? t("generateNowStarting") : t("generateNowRun")}
        </button>
        <a className="btn btn-quiet btn-sm" href="#/queue" data-testid="scene-studio-gen-queue">
          {t("generateNowOpenQueue")}
        </a>
        <a className="btn btn-quiet btn-sm" href="#/gallery" data-testid="scene-studio-gen-media">
          {t("generateNowOpenMedia")}
        </a>
      </div>
      {lastJob && (
        <p
          className="muted scene-generate-status"
          data-testid="scene-studio-gen-status"
          data-job-status={lastJob.status}
        >
          {t("generateNowStatus", { status: lastJob.status })}
          {!["completed", "failed", "cancelled"].includes(lastJob.status) && lastJob.progress > 0
            ? ` · ${lastJob.progress}%`
            : ""}
        </p>
      )}
      {result && (
        <div className="scene-generate-result" data-testid="scene-studio-gen-result" data-result-path={result.path}>
          <p className="muted scene-generate-status">
            {t("resultTitle")}: {result.path.split(/[\\/]/).pop() || result.path}
            {result.modelName ? ` · ${result.modelName}` : ""}
          </p>
          <div className="scene-refs-toolbar">
            {onUseAsReference && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                data-testid="scene-studio-gen-use-result"
                disabled={disabled}
                onClick={() => onUseAsReference(result.path)}
              >
                {t("useResultAsReference")}
              </button>
            )}
            {onUseAsStartFrame && isSceneImagePath(result.path) && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                data-testid="scene-studio-gen-use-start"
                disabled={disabled}
                onClick={() => onUseAsStartFrame(result.path)}
              >
                {t("useResultAsStartFrame")}
              </button>
            )}
            <a className="btn btn-quiet btn-sm" href="#/gallery" data-testid="scene-studio-gen-result-media">
              {t("generateNowOpenMedia")}
            </a>
          </div>
        </div>
      )}
      {error && (
        <p className="error-text" role="alert" data-testid="scene-studio-gen-error">{error}</p>
      )}
    </section>
  );
}
