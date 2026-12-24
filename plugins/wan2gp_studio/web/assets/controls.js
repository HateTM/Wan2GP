// WanGP Studio 1.7 - controls renderer (ST17-02) and field states (ST17-06).
//
// Renders the parameter descriptors produced by parameter-schema.js and keeps
// them in sync with parameter-state.js. The markup builders are pure strings so
// the static test-suite can assert on them without a DOM; `mount()` is the only
// part that touches the document.
//
// Design rules that matter for the UX:
//   * typing never re-renders the whole inspector (only the edited field's
//     status is refreshed), so focus and caret position survive;
//   * an invalid value is reported inline and never reaches the settings
//     object;
//   * "Modified" is a text badge plus a reset button, never colour alone;
//   * every control is a native input/select/textarea, so keyboard and screen
//     reader behaviour comes from the platform.
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.WanGPStudioControls = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  function escapeHtml(value) {
    return String(value === undefined || value === null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  const escapeAttr = escapeHtml;

  const DEFAULT_ID_PREFIX = "ctl-";

  function fieldId(key, prefix) {
    return (prefix || DEFAULT_ID_PREFIX) + String(key).replace(/[^A-Za-z0-9_-]/g, "_");
  }

  function displayValue(param, value) {
    if (value === undefined || value === null) return "";
    if (typeof value === "boolean") return value ? "on" : "off";
    return String(value);
  }

  // A slider needs both bounds to be meaningful; when the model does not
  // declare them we fall back to a plain number field instead of inventing a
  // range.
  function controlFor(param) {
    let control = param.control || "text";
    const numeric = param.type === "integer" || param.type === "number";
    const missing = (value) => value === null || value === undefined;
    if (param.type === "boolean") control = "toggle";
    if (param.choices && param.choices.length && control !== "toggle") control = "select";
    if (control === "slider" && (missing(param.min) || missing(param.max))) control = "number";
    if (control === "stepper" && !numeric) control = "number";
    if (["toggle", "select", "slider", "stepper", "number", "text", "textarea"].indexOf(control) < 0) {
      control = numeric ? "number" : "text";
    }
    return control;
  }

  function choicesFor(param, value) {
    const choices = (param.choices || []).slice();
    const hasEmpty = choices.some((choice) => String(choice.value) === "");
    if (!hasEmpty) choices.unshift({ label: "Model default", value: "" });
    const current = value === undefined || value === null ? "" : String(value);
    if (!choices.some((choice) => String(choice.value) === current)) {
      choices.push({ label: current + " (current)", value: current });
    }
    return choices;
  }

  function numericAttrs(param) {
    const attrs = [];
    if (param.min !== null && param.min !== undefined) attrs.push('min="' + escapeAttr(param.min) + '"');
    if (param.max !== null && param.max !== undefined) attrs.push('max="' + escapeAttr(param.max) + '"');
    const step = param.step === null || param.step === undefined
      ? (param.type === "integer" ? 1 : "any")
      : param.step;
    attrs.push('step="' + escapeAttr(step) + '"');
    if (param.type === "integer") attrs.push('inputmode="numeric"');
    return attrs.join(" ");
  }

  function unitMarkup(param) {
    return param.unit ? '<span class="ctl-unit">' + escapeHtml(param.unit) + "</span>" : "";
  }

  function bodyMarkup(param, value, prefix) {
    const control = controlFor(param);
    const id = fieldId(param.key, prefix);
    const data = ' data-key="' + escapeAttr(param.key) + '"';
    const disabled = param.disabled ? " disabled" : "";
    if (control === "toggle") {
      const on = value === true || value === "true" || value === 1;
      return '<button type="button" class="ctl-switch" role="switch" id="' + id + '"' + data +
        ' aria-checked="' + (on ? "true" : "false") + '"' + disabled + "><span>" + (on ? "On" : "Off") + "</span></button>";
    }
    if (control === "select") {
      const choices = choicesFor(param, value);
      const current = value === undefined || value === null ? "" : String(value);
      return '<select class="ctl-select" id="' + id + '"' + data + disabled + ">" +
        choices.map((choice) => {
          const selected = String(choice.value) === current ? " selected" : "";
          return '<option value="' + escapeAttr(choice.value) + '"' + selected + ">" + escapeHtml(choice.label) + "</option>";
        }).join("") + "</select>";
    }
    if (control === "slider") {
      const current = value === undefined || value === null || value === "" ? param.min : value;
      return '<div class="ctl-slider-row">' +
        '<input type="range" class="ctl-range" id="' + id + '"' + data + " " + numericAttrs(param) +
        ' value="' + escapeAttr(current) + '"' + disabled + ">" +
        '<input type="number" class="ctl-number" data-role="mirror"' + data + " " + numericAttrs(param) +
        ' value="' + escapeAttr(displayValue(param, value)) + '"' + disabled + ">" +
        "</div>" + unitMarkup(param);
    }
    if (control === "stepper" || control === "number") {
      return '<div class="ctl-number-row"><input type="number" class="ctl-number" id="' + id + '"' + data + " " +
        numericAttrs(param) + ' value="' + escapeAttr(displayValue(param, value)) + '"' +
        (param.control === "seed" ? ' placeholder="-1"' : "") + disabled + ">" + unitMarkup(param) + "</div>";
    }
    if (control === "textarea") {
      return '<textarea class="ctl-textarea" id="' + id + '" rows="3"' + data + disabled + ">" +
        escapeHtml(displayValue(param, value)) + "</textarea>";
    }
    return '<input type="text" class="ctl-text" id="' + id + '"' + data + ' value="' +
      escapeAttr(displayValue(param, value)) + '"' + disabled + ">";
  }

  // A field is in one of five states (ST17-03): default (no badge), modified,
  // inherited from a connected node, unsupported by the current model, or both.
  // Each is a text badge, never colour alone.
  function normalizeState(input) {
    if (input && typeof input === "object") {
      return {
        modified: Boolean(input.modified),
        inherited: Boolean(input.inherited),
        unsupported: Boolean(input.unsupported),
      };
    }
    return { modified: Boolean(input), inherited: false, unsupported: false };
  }

  function stateBadges(param, state) {
    const parts = [];
    if (state.inherited) {
      parts.push('<span class="ctl-status ctl-status-inherited" data-state="inherited">From node</span>');
    }
    if (state.unsupported) {
      parts.push('<span class="ctl-status ctl-status-unsupported" data-state="unsupported">Not supported</span>');
    }
    // The Modified badge always exists so a keystroke can reveal it without
    // re-rendering the field; refreshField toggles it.
    const showModified = state.modified && !state.inherited && !state.unsupported;
    parts.push('<span class="ctl-status" data-status="' + escapeAttr(param.key) + '"' + (showModified ? "" : " hidden") + ">Modified</span>");
    return parts.join("");
  }

  function fieldMarkup(param, value, modified, prefix) {
    const control = controlFor(param);
    const state = normalizeState(modified);
    const id = fieldId(param.key, prefix);
    return '<div class="ctl-field" data-field="' + escapeAttr(param.key) + '" data-control="' + control + '"' +
      (state.modified ? ' data-modified="1"' : "") +
      (state.inherited ? ' data-inherited="1"' : "") + ">" +
      '<div class="ctl-head">' +
        '<label class="ctl-label" for="' + id + '">' + escapeHtml(param.label) + "</label>" +
        stateBadges(param, state) +
        '<button type="button" class="ctl-reset" data-action="reset-field" data-key="' + escapeAttr(param.key) + '"' +
          ' title="Reset to the model default"' + (state.modified && !state.inherited ? "" : " hidden") + ">Reset</button>" +
      "</div>" +
      '<div class="ctl-body">' + bodyMarkup(param, value, prefix) + "</div>" +
      (param.description ? '<p class="ctl-desc">' + escapeHtml(param.description) + "</p>" : "") +
      '<p class="ctl-error" data-error="' + escapeAttr(param.key) + '" role="alert" hidden></p>' +
      "</div>";
  }

  function sectionMarkup(group, state, prefix) {
    const params = group.params || [];
    return '<section class="ctl-section" data-group="' + escapeAttr(group.id) + '" aria-labelledby="ctl-title-' + escapeAttr(group.id) + '">' +
      '<div class="ctl-section-head">' +
        '<h3 class="ctl-section-title" id="ctl-title-' + escapeAttr(group.id) + '">' + escapeHtml(group.label) + "</h3>" +
        '<button type="button" class="ctl-section-reset" data-action="reset-group" data-group="' + escapeAttr(group.id) + '">Reset section</button>' +
      "</div>" +
      (group.hint ? '<p class="ctl-section-hint">' + escapeHtml(group.hint) + "</p>" : "") +
      '<div class="ctl-fields">' + params.map((param) => {
        const value = state ? state.value(param.key) : param.value;
        const modified = state ? state.isModified(param.key) : Boolean(param.modified);
        return fieldMarkup(param, value, modified, prefix);
      }).join("") + "</div>" +
      "</section>";
  }

  function inspectorMarkup(groups, state, prefix) {
    if (!groups || !groups.length) {
      return '<div class="ctl-empty">This model exposes no editable generation parameter. Everything is still reachable in the advanced JSON.</div>';
    }
    return groups.map((group) => sectionMarkup(group, state, prefix)).join("");
  }

  // ---------------------------------------------------------------------
  // mounting / events
  // ---------------------------------------------------------------------
  function mount(host, options) {
    options = options || {};
    const state = options.state;
    const idPrefix = options.idPrefix || DEFAULT_ID_PREFIX;
    let schema = options.schema;
    if (!host) return null;

    function field(key) {
      return host.querySelector('[data-field="' + cssEscape(key) + '"]');
    }

    function showError(key, message) {
      const node = host.querySelector('[data-error="' + cssEscape(key) + '"]');
      if (!node) return;
      node.textContent = message || "";
      node.hidden = !message;
      const wrapper = node.parentNode;
      if (wrapper && wrapper.classList) wrapper.classList.toggle("has-error", Boolean(message));
    }

    function refreshField(key) {
      const node = field(key);
      if (!node || !state) return;
      const modified = state.isModified(key);
      const status = node.querySelector("[data-status]");
      const reset = node.querySelector('[data-action="reset-field"]');
      // an inherited value keeps its "From node" badge; editing the local
      // fallback must not claim it as a modification
      const inherited = node.hasAttribute("data-inherited");
      if (status) status.hidden = inherited || !modified;
      if (reset) reset.hidden = inherited || !modified;
      if (modified) node.setAttribute("data-modified", "1");
      else node.removeAttribute("data-modified");
    }

    function commit(param, raw, element) {
      const result = (root && root.WanGPStudioParameters ? root.WanGPStudioParameters : requireSchema()).coerce(param, raw);
      if (!result.ok) {
        showError(param.key, result.error);
        return false;
      }
      showError(param.key, "");
      state.setValue(param.key, result.value);
      refreshField(param.key);
      if (typeof options.onCommit === "function") options.onCommit(param.key, result.value, param);
      return true;
    }

    function paramFor(key) {
      return (schema && schema.byKey && schema.byKey[key]) || null;
    }

    host.addEventListener("input", (event) => {
      const target = event.target;
      if (!target || !target.dataset || !target.dataset.key) return;
      const key = target.dataset.key;
      const param = paramFor(key);
      if (!param) return;
      if (target.classList.contains("ctl-range")) {
        const mirror = target.parentNode.querySelector('[data-role="mirror"]');
        if (mirror) mirror.value = target.value;
        commit(param, target.value, target);
        return;
      }
      if (target.classList.contains("ctl-text") || target.classList.contains("ctl-textarea")) {
        // Free text is committed live: there is nothing to validate and the
        // Advanced JSON must reflect every keystroke.
        state.setValue(key, target.value);
        refreshField(key);
        if (typeof options.onCommit === "function") options.onCommit(key, target.value, param);
      }
    });

    host.addEventListener("change", (event) => {
      const target = event.target;
      if (!target || !target.dataset || !target.dataset.key) return;
      const key = target.dataset.key;
      const param = paramFor(key);
      if (!param) return;
      if (target.classList.contains("ctl-number")) {
        const ok = commit(param, target.value, target);
        const slider = target.parentNode.parentNode.querySelector(".ctl-range");
        if (!ok) {
          target.value = displayValue(param, state.value(key));
        } else if (slider && !target.classList.contains("ctl-range")) {
          slider.value = state.value(key);
        }
        return;
      }
      if (target.classList.contains("ctl-select") || target.classList.contains("ctl-text") || target.classList.contains("ctl-textarea")) {
        commit(param, target.value, target);
      }
    });

    host.addEventListener("click", (event) => {
      // A switch is a button, so it never emits change/input: toggle it here
      // and commit like a checkbox would.
      const switchButton = event.target.closest ? event.target.closest(".ctl-switch") : null;
      if (switchButton && switchButton.dataset && switchButton.dataset.key) {
        const key = switchButton.dataset.key;
        const next = switchButton.getAttribute("aria-checked") !== "true";
        switchButton.setAttribute("aria-checked", next ? "true" : "false");
        switchButton.textContent = next ? "On" : "Off";
        const param = paramFor(key);
        if (param) commit(param, next, switchButton);
        return;
      }
      const button = event.target.closest ? event.target.closest("[data-action]") : null;
      if (!button) return;
      const action = button.dataset.action;
      if (action === "reset-field") {
        const key = button.dataset.key;
        state.resetField(key);
        const param = paramFor(key);
        const node = field(key);
        if (node && param) {
          writeControlValue(node, param, state.value(key));
          refreshField(key);
        }
        if (typeof options.onCommit === "function") options.onCommit(key, state.value(key), param);
        return;
      }
      if (action === "reset-group") {
        const groupId = button.dataset.group;
        state.resetGroup(groupId);
        render();
        if (typeof options.onResetGroup === "function") options.onResetGroup(groupId);
        if (typeof options.onCommit === "function") options.onCommit(null, null, null);
      }
    });

    // Writes a value into whichever control the field mounted. Scoped to the
    // field body on purpose: the reset button also carries data-key, so a
    // whole-field query returned the button and swallowed the write.
    function writeControlValue(node, param, value) {
      const controls = node.querySelectorAll(".ctl-body [data-key]");
      for (let index = 0; index < controls.length; index += 1) {
        const control = controls[index];
        if (control.classList.contains("ctl-switch")) {
          const on = value === true;
          control.setAttribute("aria-checked", on ? "true" : "false");
          control.textContent = on ? "On" : "Off";
        } else if (control.classList.contains("ctl-select")) {
          control.value = value === undefined || value === null ? "" : String(value);
        } else {
          control.value = displayValue(param, value);
        }
      }
    }

    function render(nextSchema) {
      if (nextSchema) schema = nextSchema;
      host.innerHTML = inspectorMarkup(schema ? schema.groups : [], state, idPrefix);
      return host;
    }

    function requireSchema() {
      return (root && root.WanGPStudioParameters) || { coerce: (param, raw) => ({ ok: true, value: raw }) };
    }

    render();
    return { render: render, refreshField: refreshField, showError: showError, setSchema: (next) => { schema = next; } };
  }

  function cssEscape(value) {
    return String(value).replace(/["\\]/g, "\\$&");
  }

  return {
    escapeHtml: escapeHtml,
    escapeAttr: escapeAttr,
    fieldId: fieldId,
    controlFor: controlFor,
    bodyMarkup: bodyMarkup,
    fieldMarkup: fieldMarkup,
    sectionMarkup: sectionMarkup,
    inspectorMarkup: inspectorMarkup,
    mount: mount
  };
});
