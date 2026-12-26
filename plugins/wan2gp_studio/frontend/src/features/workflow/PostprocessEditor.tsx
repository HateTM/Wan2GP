// Structured editor for a postprocess node: stage, processor and its parameters, all read from WanGP's processor catalog.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Edge } from "@xyflow/react";
import type { ProcessorCatalog, ProcessorParameter, ProcessorProcess, WeightsStatus } from "../../api/graphs";
import { MediaPickerDialog, type PickedMedia } from "../media/MediaPickerDialog";
import "../parameters/parameters.css";
import type { StudioFlowNode } from "./reactFlowAdapter";
import {
  MULTIPLIER,
  SOURCE_KEYS,
  changeProcess,
  defaultParameters,
  displayValue,
  findProcess,
  formatScale,
  hasInput,
  parameterLabel,
  pickProcess,
  processesForType,
  readPostprocessState,
  setParameterValue,
  sourceMediaKind,
  sourcePath,
  writePostprocessState,
  type PostprocessState,
} from "./postprocessParams";

export interface PostprocessEditorProps {
  node: StudioFlowNode;
  catalog: ProcessorCatalog | undefined;
  nodes: StudioFlowNode[];
  edges: Edge[];
  onUpdate: (params: Record<string, unknown>) => void;
}

export function PostprocessEditor({ node, catalog, nodes, edges, onUpdate }: PostprocessEditorProps) {
  const params = node.data.params || {};
  const state = useMemo(() => readPostprocessState(params, catalog), [params, catalog]);
  const mediaKind = useMemo(() => sourceMediaKind(node, nodes, edges), [node, nodes, edges]);
  const stages = catalog?.process_types ?? [];
  const options = processesForType(catalog, state.processType);
  const process = findProcess(catalog, state.processType, state.processId);
  const scale = process?.parameters.find((parameter) => parameter.name === MULTIPLIER);
  const others = process?.parameters.filter((parameter) => parameter.name !== MULTIPLIER) ?? [];
  const sourceConnected = hasInput(edges, node.id, "media");
  const audioConnected = hasInput(edges, node.id, "audio");
  const [pickerFor, setPickerFor] = useState<ProcessorParameter | null>(null);

  const commit = (next: PostprocessState) => onUpdate(writePostprocessState(params, next));
  const selectStage = (processType: string) => {
    const picked = pickProcess(catalog, processType, mediaKind);
    commit({ processType, processId: picked?.id ?? "", parameters: defaultParameters(picked) });
  };
  const selectProcess = (processId: string) =>
    commit(changeProcess(state, findProcess(catalog, state.processType, processId)));
  const setParameter = (parameter: ProcessorParameter, raw: unknown) =>
    commit({ ...state, parameters: setParameterValue(state.parameters, parameter, raw) });
  const setSource = (path: string) => {
    const next: Record<string, unknown> = { ...params };
    for (const key of SOURCE_KEYS) delete next[key];
    if (path.trim()) next.media_source = path;
    onUpdate(next);
  };
  const rejectForMedia = (candidate: ProcessorProcess) => Boolean(mediaKind && !candidate.media.includes(mediaKind));
  const unselectable = (candidate: ProcessorProcess) => candidate.status === "disabled" || rejectForMedia(candidate);

  return (
    <div className="wf-postprocess" data-testid="postprocess-editor" data-process-type={state.processType} data-process-id={state.processId}>
      <div className="pf-field">
        <div className="pf-head">
          <label className="pf-label" htmlFor={`pp-stage-${node.id}`}>Process</label>
        </div>
        <select
          id={`pp-stage-${node.id}`}
          className="pf-select"
          data-testid="postprocess-type-select"
          value={state.processType}
          disabled={stages.length === 0}
          onChange={(event) => selectStage(event.target.value)}
        >
          {stages.length === 0 || !stages.some((stage) => stage.id === state.processType) ? (
            <option value={state.processType}>{state.processType || "(processor catalog unavailable)"}</option>
          ) : null}
          {stages.map((stage) => (
            <option key={stage.id} value={stage.id}>{stage.label}</option>
          ))}
        </select>
      </div>

      <div className="pf-field">
        <div className="pf-head">
          <label className="pf-label" htmlFor={`pp-processor-${node.id}`}>Processor</label>
          {process?.status === "disabled" ? (
            <span className="pf-badge pf-badge-unsupported" data-state="unsupported">Unavailable</span>
          ) : null}
          {process && rejectForMedia(process) ? (
            <span className="pf-badge pf-badge-unsupported" data-state="unsupported">Not for {mediaKind}s</span>
          ) : null}
        </div>
        <select
          id={`pp-processor-${node.id}`}
          className="pf-select"
          data-testid="postprocess-processor-select"
          value={state.processId}
          disabled={options.length === 0}
          onChange={(event) => selectProcess(event.target.value)}
        >
          {options.length === 0 ? <option value={state.processId}>{state.processId || "(none registered)"}</option> : null}
          {options.map((candidate) => (
            <option key={candidate.id} value={candidate.id} disabled={unselectable(candidate)} data-status={candidate.status}>
              {candidate.label}
              {candidate.status === "disabled" ? " — unavailable" : rejectForMedia(candidate) ? ` — not for ${mediaKind}s` : ""}
            </option>
          ))}
        </select>
        {process?.status === "disabled" && process.reason_disabled ? (
          <p className="pf-error" role="alert">{process.reason_disabled}</p>
        ) : null}
        {process?.description ? <p className="pf-desc">{process.description}</p> : null}
        <WeightsNote weights={process?.weights} />
      </div>

      {options.length === 0 ? (
        <p className="muted wf-postprocess-note">
          WanGP's processor catalog is not available in this session: set process_type, method and parameters in the JSON below.
        </p>
      ) : null}

      {scale ? (
        <div className="pf-field" data-param={MULTIPLIER}>
          <div className="pf-head">
            <label className="pf-label" htmlFor={`pp-scale-${node.id}`}>{parameterLabel(scale)}</label>
          </div>
          <select
            id={`pp-scale-${node.id}`}
            className="pf-select"
            data-testid="postprocess-param-multiplier"
            value={String(displayValue(scale, state.parameters[MULTIPLIER]))}
            onChange={(event) => setParameter(scale, event.target.value)}
          >
            {(scale.enum ?? []).map((item) => (
              <option key={String(item)} value={String(item)}>{formatScale(item)}</option>
            ))}
          </select>
          {scale.description ? <p className="pf-desc">{scale.description}</p> : null}
        </div>
      ) : null}

      {others.map((parameter) => (
        <ParameterControl
          key={parameter.name}
          node={node}
          parameter={parameter}
          value={state.parameters[parameter.name]}
          suppliedByInput={audioConnected && parameter.name === "audio_source"}
          onChange={setParameter}
          onPick={() => setPickerFor(parameter)}
        />
      ))}

      {!sourceConnected ? (
        <div className="pf-field">
          <div className="pf-head">
            <label className="pf-label" htmlFor={`pp-source-${node.id}`}>Source file</label>
          </div>
          <input
            id={`pp-source-${node.id}`}
            type="text"
            className="pf-text"
            data-testid="postprocess-source-path"
            placeholder="Path of the image, video or audio to process"
            value={sourcePath(params)}
            onChange={(event) => setSource(event.target.value)}
          />
        </div>
      ) : null}

      {pickerFor ? (
        <MediaPickerDialog
          kind={
            pickerFor.media_type === "image" || pickerFor.media_type === "video" || pickerFor.media_type === "audio"
              ? pickerFor.media_type
              : "any"
          }
          onSelect={(items: PickedMedia[]) => {
            const first = items[0];
            if (first) setParameter(pickerFor, first.path);
            setPickerFor(null);
          }}
          onClose={() => setPickerFor(null)}
        />
      ) : null}
    </div>
  );
}

/** A number input that keeps what is being typed ("-1", "1.") until it parses. */
function NumberField({ id, testId, value, min, max, step, onCommit }: {
  id: string;
  testId: string;
  value: unknown;
  min?: number;
  max?: number;
  step: number | "any";
  onCommit: (value: number) => void;
}) {
  const text = (next: unknown) => (next === undefined || next === "" ? "" : String(next));
  const [draft, setDraft] = useState(() => text(value));
  const focused = useRef(false);
  useEffect(() => {
    if (!focused.current) setDraft(text(value));
  }, [value]);
  return (
    <input
      type="number"
      id={id}
      className="pf-number"
      data-testid={testId}
      min={min}
      max={max}
      step={step}
      value={draft}
      onFocus={() => { focused.current = true; }}
      onChange={(event) => {
        setDraft(event.target.value);
        const number = event.target.value.trim() === "" ? NaN : Number(event.target.value);
        if (Number.isFinite(number)) onCommit(number);
      }}
      onBlur={() => {
        focused.current = false;
        setDraft(text(value));
      }}
    />
  );
}

function ParameterControl({ node, parameter, value, suppliedByInput, onChange, onPick }: {
  node: StudioFlowNode;
  parameter: ProcessorParameter;
  value: unknown;
  suppliedByInput: boolean;
  onChange: (parameter: ProcessorParameter, raw: unknown) => void;
  onPick: () => void;
}) {
  const id = `pp-param-${node.id}-${parameter.name}`;
  const testId = `postprocess-param-${parameter.name}`;
  const label = parameterLabel(parameter);
  const shown = displayValue(parameter, value);
  const asText = typeof shown === "string" ? shown : "";
  const integerStep = parameter.type === "integer" ? 1 : "any";
  const numberField = (withSlider: boolean) => {
    const field = (
      <NumberField id={id} testId={testId} value={shown} min={parameter.minimum} max={parameter.maximum}
        step={parameter.step ?? integerStep} onCommit={(next) => onChange(parameter, next)} />
    );
    if (!withSlider) return <div className="pf-number-row">{field}</div>;
    const numeric = typeof shown === "number" && Number.isFinite(shown) ? shown : (parameter.minimum ?? 0);
    return (
      <div className="pf-slider-row">
        <input
          type="range"
          className="pf-range"
          min={parameter.minimum}
          max={parameter.maximum}
          step={parameter.step ?? "any"}
          value={numeric}
          aria-label={`${label} slider`}
          onChange={(event) => onChange(parameter, event.target.value)}
        />
        {field}
      </div>
    );
  };
  let body: ReactNode;
  if (parameter.enum?.length) {
    body = (
      <select id={id} className="pf-select" data-testid={testId} value={String(shown)} onChange={(event) => onChange(parameter, event.target.value)}>
        {parameter.enum.map((item) => (
          <option key={String(item)} value={String(item)}>{typeof item === "number" ? formatScale(item) : String(item)}</option>
        ))}
      </select>
    );
  } else if (parameter.type === "boolean") {
    const on = shown === true;
    body = (
      <button type="button" id={id} className={`pf-switch${on ? " is-on" : ""}`} role="switch" aria-checked={on} data-testid={testId}
        onClick={() => onChange(parameter, !on)}>
        <span className="pf-switch-track"><span className="pf-switch-thumb" /></span>
        <span>{on ? "On" : "Off"}</span>
      </button>
    );
  } else if (parameter.type === "number" || parameter.type === "integer") {
    const bounded = typeof parameter.minimum === "number" && typeof parameter.maximum === "number" && parameter.minimum < parameter.maximum;
    body = numberField(bounded);
  } else if (parameter.type === "array") {
    body = (
      <textarea id={id} className="pf-textarea" rows={2} data-testid={testId} placeholder="One file path per line"
        value={Array.isArray(shown) ? shown.join("\n") : ""} onChange={(event) => onChange(parameter, event.target.value)} />
    );
  } else if (parameter.media_type) {
    body = (
      <div className="pf-number-row" style={{ gap: 6 }}>
        <input type="text" id={id} className="pf-text" data-testid={testId} placeholder={`${parameter.media_type || "media"} file`} value={asText}
          onChange={(event) => onChange(parameter, event.target.value)} />
        <button type="button" className="btn btn-quiet btn-sm" onClick={onPick}>Choose…</button>
      </div>
    );
  } else if (parameter.component === "textbox" || /prompt/.test(parameter.name)) {
    body = (
      <textarea id={id} className="pf-textarea" rows={2} data-testid={testId} value={asText}
        onChange={(event) => onChange(parameter, event.target.value)} />
    );
  } else {
    body = (
      <input type="text" id={id} className="pf-text" data-testid={testId} value={asText}
        onChange={(event) => onChange(parameter, event.target.value)} />
    );
  }
  return (
    <div className="pf-field" data-param={parameter.name}>
      <div className="pf-head">
        <label className="pf-label" htmlFor={id}>{label}</label>
        {suppliedByInput ? (
          <span className="pf-badge pf-badge-inherited" data-state="inherited">From input</span>
        ) : parameter.required ? (
          <span className="pf-badge pf-badge-modified" data-state="required">Required</span>
        ) : null}
      </div>
      {body}
      {parameter.description ? <p className="pf-desc">{parameter.description}</p> : null}
    </div>
  );
}

function WeightsNote({ weights }: { weights?: WeightsStatus }) {
  if (!weights || (weights.status !== "missing" && weights.status !== "installed")) return null;
  const missing = weights.status === "missing";
  return (
    <span className="muted wf-postprocess-note" data-testid="postprocess-weights" data-state={weights.status} title={weights.missing.join("\n")}>
      {missing ? "Weights not installed yet: WanGP downloads them on first use" : "Weights installed"}
    </span>
  );
}
