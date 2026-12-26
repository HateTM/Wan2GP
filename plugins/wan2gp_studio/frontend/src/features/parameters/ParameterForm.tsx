import React, { memo, useEffect, useRef, useState } from "react";
import type { ChoiceItem } from "../../api/types";
import { formatCount } from "../../utils/format";
import {
  coerce,
  effectiveControl,
  isPlainObject,
  type ParameterDescriptor,
  type ParameterSchema,
} from "./schemaAdapter";
import { getParameterValue, parameterStatus, type ParameterStatus } from "./parameterState";
import "./parameters.css";

export function fieldDomId(key: string): string {
  return `pf-${key.replace(/[^A-Za-z0-9_-]/g, "_")}`;
}

export function optionsForSelect(descriptor: ParameterDescriptor, value: unknown): ChoiceItem[] {
  const options = descriptor.choices.slice();
  const hasEmpty = options.some((choice) => String(choice.value) === "");
  if (!hasEmpty) {
    options.unshift({ label: "Model default (reset override)", value: "" });
  }
  const current = value === undefined || value === null ? "" : String(value);
  if (current !== "" && !options.some((choice) => String(choice.value) === current)) {
    options.push({ label: `${current} (current)`, value: current });
  }
  return options;
}

function displayDraft(value: unknown): string {
  if (value === undefined || value === null) return "";
  return String(value);
}

export interface ParameterFieldProps {
  descriptor: ParameterDescriptor;
  value: unknown;
  status: ParameterStatus;
  inherited?: boolean;
  onChange: (descriptor: ParameterDescriptor, nextValue: unknown) => void;
  onReset: (descriptor: ParameterDescriptor) => void;
}

function ParameterFieldInner({ descriptor, value, status, inherited = false, onChange, onReset }: ParameterFieldProps) {
  const control = effectiveControl(descriptor);
  const disabled = descriptor.disabled || status === "inherited" || inherited;
  const id = fieldDomId(descriptor.key);

  // Local draft + focus guard: external updates never overwrite what the user
  // is typing right now, and invalid strings never enter settings.
  const [draft, setDraft] = useState<string>(() => displayDraft(value));
  const [error, setError] = useState<string>("");
  const focusedRef = useRef(false);

  useEffect(() => {
    if (!focusedRef.current) {
      setDraft(displayDraft(value));
      setError("");
    }
  }, [value]);

  const commitNumeric = (raw: string, blur: boolean) => {
    const result = coerce(descriptor, raw);
    if (result.ok && result.value !== undefined) {
      setError("");
      onChange(descriptor, result.value);
      return;
    }
    if (blur && (raw.trim() === "" || result.value === undefined)) {
      setError("");
      setDraft("");
      onChange(descriptor, undefined); // back to model default
      return;
    }
    if (!result.ok) setError(result.error || "Invalid value");
  };

  const commitText = (raw: string) => {
    onChange(descriptor, raw === "" ? undefined : raw);
  };

  const header = (
    <div className="pf-head">
      <label className="pf-label" htmlFor={id}>{descriptor.label}</label>
      {status === "unsupported" ? (
        <span className="pf-badge pf-badge-unsupported" data-state="unsupported">Not supported</span>
      ) : status === "inherited" ? (
        <span className="pf-badge pf-badge-inherited" data-state="inherited">From node</span>
      ) : status === "modified" ? (
        <span className="pf-badge pf-badge-modified" data-state="modified">Modified</span>
      ) : null}
      {status === "modified" && !disabled ? (
        <button type="button" className="pf-reset" data-action="reset-field" onClick={() => { setDraft(""); setError(""); onReset(descriptor); }}>
          Reset
        </button>
      ) : null}
    </div>
  );

  const description = descriptor.description ? <p className="pf-desc">{descriptor.description}</p> : null;
  const errorNode = error ? <p className="pf-error" role="alert">{error}</p> : null;
  const unit = descriptor.unit ? <span className="pf-unit">{descriptor.unit}</span> : null;

  let body: React.ReactNode = null;
  if (control === "toggle") {
    const on = value === true || value === "true" || value === 1;
    body = (
      <button
        type="button"
        id={id}
        className={`pf-switch${on ? " is-on" : ""}`}
        role="switch"
        aria-checked={on}
        disabled={disabled}
        onClick={() => onChange(descriptor, !on)}
      >
        <span className="pf-switch-track"><span className="pf-switch-thumb" /></span>
        <span>{on ? "On" : "Off"}</span>
      </button>
    );
  } else if (control === "select") {
    const options = optionsForSelect(descriptor, value);
    const current = value === undefined || value === null ? "" : String(value);
    body = (
      <select
        id={id}
        className="pf-select"
        value={options.some((opt) => String(opt.value) === current) ? current : ""}
        disabled={disabled}
        onChange={(event) => {
          const raw = event.target.value;
          if (raw === "" && !descriptor.choices.some((choice) => String(choice.value) === "")) {
            onChange(descriptor, undefined);
            return;
          }
          const result = coerce(descriptor, raw);
          if (result.ok) onChange(descriptor, result.value);
        }}
      >
        {options.map((option, index) => (
          <option key={`${String(option.value)}-${index}`} value={String(option.value)}>
            {option.label}
          </option>
        ))}
      </select>
    );
  } else if (control === "slider") {
    const numericValue = typeof value === "number" ? value : Number(value ?? descriptor.min ?? 0);
    const sliderValue = Number.isFinite(numericValue) ? numericValue : (descriptor.min ?? 0);
    body = (
      <div className="pf-slider-row">
        <input
          type="range"
          className="pf-range"
          min={descriptor.min ?? 0}
          max={descriptor.max ?? 100}
          step={descriptor.step ?? "any"}
          value={sliderValue}
          disabled={disabled}
          aria-label={`${descriptor.label} slider`}
          onChange={(event) => {
            const result = coerce(descriptor, Number(event.target.value));
            if (result.ok) onChange(descriptor, result.value);
          }}
        />
        <input
          type="number"
          id={id}
          className="pf-number"
          min={descriptor.min ?? undefined}
          max={descriptor.max ?? undefined}
          step={descriptor.step ?? "any"}
          value={draft}
          disabled={disabled}
          onFocus={() => { focusedRef.current = true; }}
          onChange={(event) => { setDraft(event.target.value); commitNumeric(event.target.value, false); }}
          onBlur={() => {
            focusedRef.current = false;
            commitNumeric(draft, true);
          }}
        />
        {unit}
      </div>
    );
  } else if (control === "number" || control === "stepper" || control === "seed") {
    body = (
      <div className="pf-number-row">
        <input
          type="number"
          id={id}
          className="pf-number"
          min={descriptor.min ?? undefined}
          max={descriptor.max ?? undefined}
          step={descriptor.step ?? (descriptor.type === "integer" ? 1 : "any")}
          inputMode={descriptor.type === "integer" ? "numeric" : "decimal"}
          placeholder={control === "seed" ? "-1" : undefined}
          value={draft}
          disabled={disabled}
          onFocus={() => { focusedRef.current = true; }}
          onChange={(event) => { setDraft(event.target.value); commitNumeric(event.target.value, false); }}
          onBlur={() => {
            focusedRef.current = false;
            commitNumeric(draft, true);
          }}
        />
        {unit}
      </div>
    );
  } else if (control === "textarea") {
    body = (
      <textarea
        id={id}
        className="pf-textarea"
        rows={3}
        value={draft}
        disabled={disabled}
        onFocus={() => { focusedRef.current = true; }}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => { focusedRef.current = false; commitText(draft); }}
      />
    );
  } else if (control === "color") {
    body = (
      <input
        type="color"
        id={id}
        className="pf-color"
        value={typeof value === "string" && /^#[0-9a-fA-F]{6}$/.test(value) ? value : "#ffffff"}
        disabled={disabled}
        onChange={(event) => onChange(descriptor, event.target.value)}
      />
    );
  } else {
    body = (
      <input
        type="text"
        id={id}
        className="pf-text"
        value={draft}
        disabled={disabled}
        onFocus={() => { focusedRef.current = true; }}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => { focusedRef.current = false; commitText(draft); }}
      />
    );
  }

  return (
    <div
      className={`pf-field${status === "modified" ? " is-modified" : ""}${error ? " has-error" : ""}`}
      data-field={descriptor.key}
      data-status={status}
      data-control={control}
    >
      {header}
      {body}
      {description}
      {errorNode}
    </div>
  );
}

function areFieldPropsEqual(prev: ParameterFieldProps, next: ParameterFieldProps): boolean {
  return (
    prev.descriptor === next.descriptor
    && prev.status === next.status
    && prev.inherited === next.inherited
    && prev.onChange === next.onChange
    && prev.onReset === next.onReset
    && (Object.is(prev.value, next.value) || valuesShallowEqual(prev.value, next.value))
  );
}

function valuesShallowEqual(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, index) => Object.is(item, b[index]));
  }
  if (isPlainObject(a) && isPlainObject(b)) {
    const ka = Object.keys(a);
    const kb = Object.keys(b);
    return ka.length === kb.length && ka.every((key) => Object.is(a[key], b[key]));
  }
  return false;
}

export const ParameterField = memo(ParameterFieldInner, areFieldPropsEqual);

export interface UnsupportedItem {
  token: string; // "key" or "custom_settings.key"
  label: string;
  value: unknown;
}

export interface ParameterFormProps {
  schema: ParameterSchema;
  settings: Record<string, unknown>;
  defaults: Record<string, unknown>;
  onChange: (descriptor: ParameterDescriptor, nextValue: unknown) => void;
  onResetField: (descriptor: ParameterDescriptor) => void;
  onResetGroup: (groupId: string) => void;
  onResetAll: () => void;
  unsupportedItems?: UnsupportedItem[];
  onDropUnsupported?: (token: string) => void;
  inheritedKeys?: string[];
  showHeader?: boolean;
  showGroupControls?: boolean;
}

export function ParameterForm({
  schema,
  settings,
  defaults,
  onChange,
  onResetField,
  onResetGroup,
  onResetAll,
  unsupportedItems = [],
  onDropUnsupported,
  inheritedKeys = [],
  showHeader = true,
  showGroupControls = false,
}: ParameterFormProps) {
  const unsupportedTokens = unsupportedItems.map((item) => item.token);
  const statusOpts = { unsupportedKeys: unsupportedTokens, inheritedKeys };
  const modifiedTotal = schema.params.filter((param) => {
    const st = parameterStatus(settings, defaults, param, statusOpts);
    return st === "modified";
  }).length;
  const [showModifiedOnly, setShowModifiedOnly] = useState(false);
  const stateKey = `studio.params.groups.v1:${schema.groups.map((group) => group.id).join("|")}`;
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>(() => {
    try {
      if (typeof sessionStorage === "undefined") return {};
      const raw = sessionStorage.getItem(stateKey);
      return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
    } catch {
      return {};
    }
  });

  useEffect(() => {
    try {
      if (typeof sessionStorage !== "undefined") sessionStorage.setItem(stateKey, JSON.stringify(openGroups));
    } catch {
      // Storage may be unavailable in private mode; open state then lives for this mount only.
    }
  }, [openGroups, stateKey]);

  const setAllGroups = (open: boolean) => {
    const next: Record<string, boolean> = {};
    for (const group of schema.groups) next[group.id] = open;
    setOpenGroups(next);
  };

  const visibleGroups = schema.groups
    .map((group, index) => ({
      group,
      index,
      modified: group.params.some((param) => parameterStatus(settings, defaults, param, statusOpts) === "modified"),
    }))
    .filter(({ group, modified }) => {
      if (!showModifiedOnly) return true;
      return modified || group.params.some((param) => parameterStatus(settings, defaults, param, statusOpts) === "modified");
    });

  return (
    <div className="pf-form" data-testid="parameter-form">
      {showHeader ? (
        <div className="pf-form-toolbar">
          <span className="muted">{formatCount(schema.params.length, "parameter")} · {modifiedTotal} modified</span>
          <button type="button" className="btn btn-quiet" data-action="reset-all" onClick={onResetAll}>
            Reset all to defaults
          </button>
        </div>
      ) : null}

      {unsupportedItems.length > 0 ? (
        <div className="pf-unsupported-panel" data-testid="unsupported-panel">
          <div className="pf-unsupported-title">
            <span className="pf-badge pf-badge-unsupported">Not supported</span>
            <span>{formatCount(unsupportedItems.length, "setting")} {unsupportedItems.length === 1 ? "is" : "are"} not declared by this model and stay in settings</span>
          </div>
          <ul className="pf-unsupported-list">
            {unsupportedItems.map((item) => (
              <li key={item.token} className="pf-unsupported-row" data-unsupported={item.token}>
                <span className="pf-badge pf-badge-unsupported" data-state="unsupported">Not supported</span>
                <code>{item.token}</code>
                <span className="pf-unsupported-value">{JSON.stringify(item.value)}</span>
                {onDropUnsupported ? (
                  <button type="button" className="btn btn-quiet btn-xs" onClick={() => onDropUnsupported(item.token)}>
                    Remove
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {showGroupControls && schema.groups.length > 1 && (
        <div className="pf-form-toolbar pf-group-toolbar">
          <button type="button" className="btn btn-quiet" onClick={() => setAllGroups(false)}>Collapse groups</button>
          <button type="button" className="btn btn-quiet" onClick={() => setAllGroups(true)}>Expand groups</button>
          <label className="pf-filter-toggle">
            <input
              type="checkbox"
              checked={showModifiedOnly}
              onChange={(event) => setShowModifiedOnly(event.target.checked)}
              data-testid="pf-modified-only"
            />
            Modified only ({modifiedTotal})
          </label>
        </div>
      )}
      {visibleGroups.length === 0 ? (
        <p className="muted pf-no-modified">No parameters differ from the model defaults. Clear “Modified only” to see everything.</p>
      ) : null}
      {visibleGroups.map(({ group, index, modified: groupModified }) => {
        const groupOpen = openGroups[group.id] ?? (groupModified || index === 0);
        const params = showModifiedOnly
          ? group.params.filter((param) => parameterStatus(settings, defaults, param, statusOpts) === "modified")
          : group.params;
        return (
          <ParameterGroupSection
            key={group.id}
            groupId={group.id}
            open={groupOpen}
            onOpenChange={(open) => setOpenGroups((prev) => ({ ...prev, [group.id]: open }))}
            label={group.label}
            hint={group.hint}
            modified={groupModified}
            onReset={() => onResetGroup(group.id)}
          >
            <div className="pf-grid">
              {params.map((descriptor) => {
                const value = getParameterValue(settings, defaults, descriptor);
                const status = parameterStatus(settings, defaults, descriptor, statusOpts);
                return (
                  <ParameterField
                    key={descriptor.key}
                    descriptor={descriptor}
                    value={value}
                    status={status}
                    inherited={status === "inherited"}
                    onChange={onChange}
                    onReset={onResetField}
                  />
                );
              })}
            </div>
          </ParameterGroupSection>
        );
      })}
    </div>
  );
}

/** Controlled details element with per-model persisted open state. */
function ParameterGroupSection({
  groupId,
  open,
  onOpenChange,
  label,
  hint,
  modified,
  onReset,
  children,
}: {
  groupId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  label: string;
  hint?: string;
  modified: boolean;
  onReset: () => void;
  children: React.ReactNode;
}) {
  return (
    <div className="pf-group" data-group={groupId}>
      <details open={open} onToggle={(e) => onOpenChange(e.currentTarget.open)}>
        <summary className="pf-group-summary">
          <span className="pf-group-title">{label}</span>
          <span className="pf-group-hint">{hint}</span>
          {modified ? <span className="pf-badge pf-badge-modified">Modified</span> : null}
        </summary>
        {children}
      </details>
      <button
        type="button"
        className="pf-reset-group"
        data-action="reset-group"
        aria-label={`Reset group: ${label}`}
        onClick={onReset}
      >
        Reset group
      </button>
    </div>
  );
}
