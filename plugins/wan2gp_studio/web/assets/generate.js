// V4.5 "Generate" - quick model -> native queue submission without building a
// graph (1.7: visual inspector, ST17-04).
//
// The view renders one parameter form from the model's own metadata
// (parameter-schema.js) instead of asking the user to edit JSON. The complete
// native settings object stays the single source of truth: every control reads
// and writes it, the advanced JSON editor shows all of it, and keys Studio does
// not understand are preserved untouched end to end.
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const S = window.WanGPStudio;
  const P = window.WanGPStudioParameters;
  const Store = window.WanGPStudioParameterState;
  const Controls = window.WanGPStudioControls;

  const state = {
    filter: "all",
    query: "",
    models: [],
    selectedModel: null,
    detail: null,
    catalog: null,
    catalogRequest: null,
    catalogModel: null,
    schema: null,
    params: null,
    presets: [],
    request: null,
    controller: null,
    perModel: new Map(),
    jsonFocused: false,
    jsonTimer: 0,
    slotMedia: {},
    conflicts: [],
    notice: null
  };

  // Input media slots per model capability. The keys are WanGP's native
  // ATTACHMENT_KEYS (wgp.py): the queue consumes them as-is, so nothing
  // invented here reaches the backend.
  const INPUT_KEY_BY_ROLE = P.INPUT_KEY_BY_ROLE;
  const ACCEPT_BY_ROLE = P.ACCEPT_BY_ROLE;

  function modelInputs(detail) {
    const meta = detail.metadata || {};
    const schema = detail.schema || {};
    const inputs = meta.inputs || schema.inputs || [];
    return Array.isArray(inputs) ? inputs.map(String) : [];
  }

  // pure helper (unit/e2e-testable): apply an uploaded media path to settings
  function applyInputPath(settings, role, path) {
    const key = INPUT_KEY_BY_ROLE[role];
    if (!key || !path) return settings;
    const next = Object.assign({}, settings);
    if (path) next[key] = String(path);
    return next;
  }

  function settingsValue(key) {
    return state.params ? state.params.value(key) : undefined;
  }

  function currentSettings() {
    return state.params ? state.params.toJSON() : {};
  }

  // ---------------------------------------------------------------------
  // advanced JSON: the full native object, kept in sync both ways
  // ---------------------------------------------------------------------
  function syncJson(force) {
    if (state.jsonFocused && !force) return;
    $("generate-settings-json").value = JSON.stringify(currentSettings(), null, 2);
    showJsonError("");
    syncUnknownCount();
  }

  function syncUnknownCount() {
    const unknown = state.params ? state.params.unknownKeys() : [];
    const node = $("generate-unknown-count");
    if (!node) return;
    node.textContent = unknown.length
      ? unknown.length + " key(s) outside this model are preserved: " + unknown.slice(0, 4).join(", ") +
        (unknown.length > 4 ? "…" : "")
      : "";
  }

  function showJsonError(message) {
    const node = $("generate-json-error");
    if (!node) return;
    node.textContent = message || "";
    node.hidden = !message;
  }

  function applyJsonText(text) {
    let parsed;
    try {
      parsed = JSON.parse(text || "{}");
    } catch (error) {
      showJsonError("Invalid JSON: " + error.message);
      return false;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      showJsonError("Settings must be a JSON object.");
      return false;
    }
    if (parsed.model_type && parsed.model_type !== state.selectedModel) {
      showJsonError("This object targets " + parsed.model_type + "; pick that model from the list first.");
      return false;
    }
    showJsonError("");
    state.params.replaceSettings(parsed);
    renderInspector();
    syncUnknownCount();
    syncPromptFields();
    setStatus("Advanced JSON applied · edits are local until submitted");
    return true;
  }

  function onJsonInput() {
    window.clearTimeout(state.jsonTimer);
    state.jsonTimer = window.setTimeout(() => applyJsonText($("generate-settings-json").value), 350);
  }

  // ---------------------------------------------------------------------
  // inspector
  // ---------------------------------------------------------------------
  function renderInspector() {
    const host = $("generate-inspector");
    if (!host || !state.schema) return;
    if (!state.controller) {
      state.controller = Controls.mount(host, {
        state: state.params,
        schema: state.schema,
        onCommit: () => {
          syncJson();
          syncSlots();
        }
      });
    } else {
      state.controller.setSchema(state.schema);
      state.controller.render(state.schema);
    }
  }

  function renderModelSummary() {
    const host = $("generate-model-summary");
    if (!host) return;
    if (!state.detail) {
      host.innerHTML = "";
      return;
    }
    const model = state.detail.model || {};
    const catalogModel = state.catalogModel || {};
    const caps = catalogModel.capabilities || {};
    const outputs = (caps.outputs || model.metadata && model.metadata.outputs || []).map(String);
    const family = catalogModel.base_name || model.base_model_type || model.architecture || "—";
    const availability = S.modelAvailability({ metadata: state.detail.metadata }) === "missing" ? "missing" : "ready";
    const rows = [
      "<span><strong>" + S.esc(model.name || state.selectedModel) + "</strong></span>",
      "<span>" + S.esc(family) + " · " + S.esc(outputs.length ? outputs.join(", ") : "unknown") + " · files " + S.esc(availability) +
        (state.schema && state.schema.loraSupported ? " · LoRA" : "") + "</span>"
    ];
    host.innerHTML = rows.join("");
  }

  function buildSchema(settings, detail, catalogModel) {
    return P.buildSchema({
      // `/api/models/<type>` splits the facts in two: `metadata` carries inputs /
      // outputs / fps, `schema.metadata` adds frames_maximum for video models.
      metadata: Object.assign({}, (detail && detail.metadata) || {}, (detail && detail.schema && detail.schema.metadata) || {}),
      caps: (catalogModel && catalogModel.capabilities) || {},
      defaults: (detail && detail.defaults) || {},
      settings: settings || {},
      nativeSettings: (catalogModel && catalogModel.native_settings) || [],
      resolutionChoices: (catalogModel && catalogModel.resolution_choices) || [],
      loraSupported: detail && detail.loras ? detail.loras.supported !== false : true
    });
  }

  // ---------------------------------------------------------------------
  // media slots (native ATTACHMENT_KEYS; never model-specific inventions)
  // ---------------------------------------------------------------------
  // ---------------------------------------------------------------------
  // media slots (native ATTACHMENT_KEYS; never model-specific inventions)
  // ---------------------------------------------------------------------
  // Media inputs all go through WanGPStudioMedia: the same accept rules, the
  // same validation and the same preview decide what a slot shows, so Generate
  // and the workflow attachment picker cannot drift apart.
  const M = window.WanGPStudioMedia;

  function slotValue(role) {
    const settings = currentSettings();
    const defaults = (state.detail && state.detail.defaults) || {};
    const key = INPUT_KEY_BY_ROLE[role];
    const raw = settings[key] || defaults[key] || "";
    return raw ? String(raw) : "";
  }

  function slotThumbMarkup(role, path) {
    const media = state.slotMedia && state.slotMedia[role];
    const id = media && media.path === path ? media.id : "";
    if (id) {
      return '<span class="input-slot-thumb" data-thumb="' + role + '">' +
        '<img src="' + S.esc(M.thumbUrl(id)) + '" alt="" loading="lazy"></span>';
    }
    return '<span class="input-slot-thumb" data-thumb="' + role + '" aria-hidden="true">' +
      M.glyph(role) + "</span>";
  }

  function slotValueText(role, path) {
    if (!path) return "No file selected";
    const media = state.slotMedia && state.slotMedia[role];
    const name = media && media.path === path ? media.name : P.baseName(path);
    const size = media && media.path === path ? M.formatSize(media.size) : "";
    return name + (size ? " · " + size : "");
  }

  function renderInputSlots(detail) {
    const host = $("generate-input-slots");
    const roles = modelInputs(detail).filter((role) => INPUT_KEY_BY_ROLE[role]);
    $("generate-inputs").hidden = roles.length === 0;
    host.innerHTML = roles.map((role) => {
      const key = INPUT_KEY_BY_ROLE[role];
      const path = slotValue(role);
      return '<div class="input-slot" data-role="' + role + '">' +
        slotThumbMarkup(role, path) +
        '<span class="input-slot-label">' + S.esc(M.label(role)) + ' guide <small>→ ' + S.esc(key) + "</small></span>" +
        '<span class="input-slot-value" data-role="' + role + '">' + S.esc(slotValueText(role, path)) + "</span>" +
        '<button class="button button-quiet input-slot-pick" data-role="' + role + '">' + (path ? "Replace" : "Pick file") + "</button>" +
        (path ? '<button class="button button-quiet input-slot-clear" data-role="' + role + '" title="Remove">✕</button>' : "") +
        '<input type="file" class="input-slot-file" data-role="' + role + '" accept="' + M.acceptFor(role) + '" hidden></div>';
    }).join("");
    host.querySelectorAll(".input-slot-pick").forEach((button) => button.addEventListener("click", () => {
      const role = button.dataset.role;
      host.querySelector('.input-slot-file[data-role="' + role + '"]').click();
    }));
    host.querySelectorAll(".input-slot-clear").forEach((button) => button.addEventListener("click", () => {
      applyInputPathToSettings(button.dataset.role, "");
      renderInputSlots(state.detail);
      syncJson();
      setStatus("Input removed · edits are local until submitted");
    }));
    host.querySelectorAll(".input-slot-file").forEach((input) => input.addEventListener("change", async () => {
      const role = input.dataset.role;
      const file = input.files && input.files[0];
      if (!file) return;
      const check = M.validate(role, file);
      if (!check.ok) {
        S.toast(check.error, true);
        input.value = "";
        return;
      }
      setStatus("Uploading " + file.name + "…");
      try {
        const media = await M.upload(file);
        state.slotMedia = state.slotMedia || {};
        state.slotMedia[role] = media;
        applyInputPathToSettings(role, media.path);
        renderInputSlots(state.detail);
        syncJson();
        setStatus("Input attached · edits are local until submitted");
      } catch (error) {
        setStatus("Upload failed");
        S.toast(error.message, true);
      } finally {
        input.value = "";
      }
    }));
  }

  // Slots reflect the live settings object, so an upload/preset/JSON edit is
  // visible without reloading the model.
  function syncSlots() {
    if (!state.detail) return;
    const host = $("generate-input-slots");
    if (!host) return;
    host.querySelectorAll(".input-slot").forEach((slot) => {
      const role = slot.dataset.role;
      const path = slotValue(role);
      const thumb = slot.querySelector(".input-slot-thumb");
      if (thumb) {
        const template = document.createElement("div");
        template.innerHTML = slotThumbMarkup(role, path);
        if (template.firstChild) thumb.replaceWith(template.firstChild);
      }
      const value = slot.querySelector(".input-slot-value");
      if (value) value.textContent = slotValueText(role, path);
      const pick = slot.querySelector(".input-slot-pick");
      if (pick) pick.textContent = path ? "Replace" : "Pick file";
      const hasClear = Boolean(slot.querySelector(".input-slot-clear"));
      if (path && !hasClear) {
        const clear = document.createElement("button");
        clear.className = "button button-quiet input-slot-clear";
        clear.dataset.role = role;
        clear.title = "Remove";
        clear.textContent = "✕";
        clear.addEventListener("click", () => {
          applyInputPathToSettings(role, "");
          syncSlots();
          syncJson();
          setStatus("Input removed · edits are local until submitted");
        });
        const pickButton = slot.querySelector(".input-slot-pick");
        if (pickButton) pickButton.after(clear);
      } else if (!path && hasClear) {
        slot.querySelector(".input-slot-clear").remove();
      }
    });
  }

  function applyInputPathToSettings(role, path) {
    const key = INPUT_KEY_BY_ROLE[role];
    if (!key) return;
    if (!path) {
      delete state.params.settings[key];
      if (state.slotMedia) delete state.slotMedia[role];
      return;
    }
    state.params.setValue(key, String(path));
  }

  // ---------------------------------------------------------------------
  // prompt fields
  // ---------------------------------------------------------------------
  function setPrompt(key, value) {
    if (!state.params) return;
    const current = state.params.settings;
    if (value) current[key] = value;
    else delete current[key];
    syncJson();
  }

  function syncPromptFields() {
    if (!state.params) return;
    $("generate-prompt").value = state.params.settings.prompt || "";
    $("generate-negative").value = state.params.settings.negative_prompt || "";
    updatePromptMeta();
  }

  function promptLimit() {
    const params = (state.schema && state.schema.params) || [];
    const param = Array.isArray(params) ? params.find((entry) => entry.key === "prompt") : null;
    const max = param ? Number(param.max) : NaN;
    return Number.isFinite(max) && max > 0 ? max : 2000;
  }

  function updatePromptMeta() {
    const prompt = $("generate-prompt");
    const negative = $("generate-negative");
    if (prompt) $("generate-prompt-count").textContent = String((prompt.value || "").length) + " / " + promptLimit();
    if (negative) {
      const length = (negative.value || "").length;
      $("generate-negative-count").textContent = length ? String(length) : "";
    }
  }

  function closeModelPop() {
    const pop = $("generate-model-pop");
    if (!pop || pop.hidden) return;
    pop.hidden = true;
    $("generate-model-card").setAttribute("aria-expanded", "false");
  }

  function closeRunMenu() {
    const menu = $("generate-submit-options");
    if (!menu || menu.hidden) return;
    menu.hidden = true;
    $("generate-submit-menu").setAttribute("aria-expanded", "false");
  }

  // The compact model card mirrors the current selection so the list can live
  // in a popover, as in the reference: one card, one dropdown.
  function syncModelCard() {
    const card = $("generate-model-card");
    if (!card) return;
    const selected = state.models.find((model) => String(model.model_type || "") === String(state.selectedModel || ""));
    const detailModel = (state.detail && state.detail.model) || null;
    const fallbackName = state.selectedModel ? ((detailModel && detailModel.name) || String(state.selectedModel)) : "";
    const name = selected ? label(selected) : (fallbackName || "Pick a model");
    const detailOutput = String(((state.detail && state.detail.metadata && state.detail.metadata.outputs) || [])[0] || "");
    const kind = selected ? S.modelCategory(selected) : (state.selectedModel ? S.modelCategory({ model_type: state.selectedModel, main_output: detailOutput }) : "");
    $("generate-model-card-name").textContent = name;
    $("generate-model-card-sub").textContent = state.selectedModel ? String(state.selectedModel) : "No model selected";
    const kindChip = $("generate-model-card-kind");
    kindChip.hidden = !kind;
    kindChip.textContent = kind ? kind.charAt(0).toUpperCase() + kind.slice(1).replace("3d", "3D") : "";
    const avatar = $("generate-model-card-avatar");
    avatar.textContent = selected || fallbackName ? (name || "?").trim().charAt(0).toUpperCase() : "?";
    avatar.className = "model-avatar" + (kind ? " " + kind : "");
  }

  // ---------------------------------------------------------------------
  // models
  // ---------------------------------------------------------------------
  function label(model) {
    const meta = model.metadata || model;
    return String(model.name || meta.name || model.model_type || "");
  }

  function renderModels() {
    syncModelCard();
    const query = state.query.trim().toLowerCase();
    const models = state.models.filter((model) => {
      const type = String(model.model_type || "");
      return (!query || (type + " " + label(model)).toLowerCase().includes(query))
        && (state.filter === "all" || S.modelCategory(model) === state.filter);
    });
    const available = state.models.filter((model) => S.modelAvailability(model) === "available").length;
    $("generate-model-count").textContent = available + "/" + state.models.length;
    if (!models.length) {
      $("generate-model-list").innerHTML = state.models.length
        ? '<div class="empty-state">No matching models.</div>'
        : '<div class="empty-state">Model catalog is not loaded yet.</div>';
      return;
    }
    $("generate-model-list").innerHTML = models.map((model) => {
      const type = String(model.model_type || "");
      const kind = S.modelCategory(model);
      const selected = state.selectedModel === type ? " selected" : "";
      const availability = S.modelAvailability(model);
      const availabilityClass = availability === "available" ? " available" : availability === "partial" ? " partial" : "";
      return '<button class="model-card' + selected + '" data-model="' + S.esc(type) + '">' +
        '<span class="model-card-top"><span class="model-avatar ' + kind + '" aria-hidden="true">' +
        S.esc((label(model) || "?").trim().charAt(0).toUpperCase()) + '</span><span class="model-card-name">' +
        S.esc(label(model)) + '</span><i class="availability' + availabilityClass + '"></i></span>' +
        '<span class="model-card-meta">' + S.esc(type) + '</span></button>';
    }).join("");
    $("generate-model-list").querySelectorAll("[data-model]").forEach((button) =>
      button.addEventListener("click", () => selectModel(button.dataset.model)));
  }

  // The workflow catalog is the only place that carries per-model
  // `native_settings` (labels, ranges, choices) and resolution choices. It is
  // cached server-side; a failure here must not block Generate, the core
  // parameters still render from the factory defaults.
  async function catalogModelFor(modelType) {
    try {
      if (!state.catalog) {
        if (!state.catalogRequest) {
          state.catalogRequest = S.api("api/workflow/catalog").then((catalog) => {
            state.catalog = catalog && Array.isArray(catalog.models) ? catalog : null;
            return state.catalog;
          }).catch(() => null).finally(() => { state.catalogRequest = null; });
        }
        await state.catalogRequest;
      }
      if (!state.catalog) return null;
      return state.catalog.models.find((model) => String(model.model_type) === String(modelType)) || null;
    } catch (_) {
      return null;
    }
  }

  function setStatus(message) {
    $("generate-state").textContent = message;
  }

  // ---------------------------------------------------------------------
  // model switching
  // ---------------------------------------------------------------------
  function showNotice(notice) {
    state.notice = notice;
    const host = $("generate-notice");
    if (!host) return;
    const drop = $("generate-notice-drop");
    const revert = $("generate-notice-revert");
    if (!notice || !notice.text) {
      host.hidden = true;
      return;
    }
    $("generate-notice-title").textContent = notice.title || "Settings notice";
    $("generate-notice-text").textContent = notice.text;
    if (drop) drop.hidden = !notice.droppable;
    if (revert) revert.hidden = !notice.revert;
    host.hidden = false;
  }

  async function selectModel(modelType, reverting = false) {
    closeModelPop();
    const request = Symbol();
    state.request = request;
    const previousSettings = state.params ? state.params.toJSON() : null;
    const previousModel = state.selectedModel;
    if (previousModel && previousSettings) state.perModel.set(previousModel, previousSettings);
    state.selectedModel = modelType;
    state.detail = null;
    state.catalogModel = null;
    state.schema = null;
    state.params = null;
    state.controller = null;
    state.conflicts = [];
    renderModels();
    $("generate-empty").hidden = true;
    $("generate-editor").hidden = true;
    $("generate-submit").disabled = true;
    setStatus("Loading model definition…");
    $("generate-model-state").textContent = "…";
    showNotice(null);
    try {
      const detail = await S.api("api/models/" + encodeURIComponent(modelType));
      if (state.request !== request) return;
      const catalogModel = await catalogModelFor(modelType);
      if (state.request !== request) return;

      state.detail = detail;
      state.catalogModel = catalogModel;
      const model = detail.model || {};
      const defaults = Object.assign({}, detail.defaults || { model_type: modelType });
      $("generate-model-title").textContent = model.name || modelType;
      $("generate-model-state").textContent = S.modelAvailability({ metadata: detail.metadata }) === "missing" ? "files missing" : "ready";

      let settings = defaults;
      let conflicts = [];
      const remembered = state.perModel.get(modelType) || previousSettings;
      if (remembered) {
        const draft = buildSchema(defaults, detail, catalogModel);
        const reconciled = P.reconcileForModel(remembered, draft, defaults);
        settings = reconciled.settings;
        conflicts = reconciled.conflicts;
      }
      state.schema = buildSchema(settings, detail, catalogModel);
      state.params = Store.create({ settings: settings, defaults: defaults, params: state.schema.params });

      $("generate-prompt").value = settings.prompt || "";
      $("generate-negative").value = settings.negative_prompt || "";
      $("generate-negative-block").open = Boolean(String(settings.negative_prompt || "").trim());
      updatePromptMeta();
      renderPresets(detail);
      renderInputSlots(detail);
      renderAdvancedAttachments();
      renderModelSummary();
      renderInspector();
      syncJson(true);
      if (window.WanGPStudioPreview) {
        const outputs = (state.schema && state.schema.outputs) || [];
        const kind = outputs.indexOf("video") >= 0 ? "video" : outputs.indexOf("image") >= 0 ? "image" : "all";
        window.WanGPStudioPreview.setKind(kind);
        window.WanGPStudioPreview.activate();
      }
      $("generate-editor").hidden = false;
      setStatus("Native WanGP defaults loaded");
      $("generate-submit").disabled = false;

      state.conflicts = conflicts;
      if (conflicts.length) {
        showNotice({
          title: "Settings carried over from " + (previousModel || "the previous model"),
          text: conflicts.slice(0, 8).join(", ") + (conflicts.length > 8 ? "…" : "") +
            " — kept so nothing is lost, but this model does not declare it. Remove them if the task rejects the settings.",
          droppable: true,
          revert: Boolean(previousModel),
          previousModel: previousModel
        });
      }
      if (!catalogModel) {
        setStatus("Native WanGP defaults loaded · model option metadata unavailable");
      }
    } catch (error) {
      if (state.request !== request) return;
      S.toast(error.message, true);
      if (!reverting && previousModel) {
        // The panel still shows the previous model: switch the selection back to it
        // so the list highlight and the settings card never disagree.
        selectModel(previousModel, true);
      } else {
        state.selectedModel = null;
        renderModels();
        setStatus("Could not load model");
        $("generate-model-state").textContent = "error";
      }
    }
  }

  function dropConflicts() {
    if (!state.params) return;
    const settings = state.params.settings;
    state.conflicts.forEach((key) => { delete settings[key]; });
    state.conflicts = [];
    showNotice(null);
    renderInspector();
    syncJson(true);
    setStatus("Unsupported settings removed");
  }

  function revertModel() {
    const previous = state.notice && state.notice.previousModel;
    if (!previous) return;
    selectModel(previous);
  }

  // ---------------------------------------------------------------------
  // presets
  // ---------------------------------------------------------------------
  function renderPresets(detail) {
    const entries = detail.presets && Array.isArray(detail.presets.settings) ? detail.presets.settings : [];
    $("generate-preset-count").textContent = entries.length ? String(entries.length) : "";
    $("generate-preset").innerHTML = entries.length
      ? entries.map((entry) => '<option value="' + S.esc(entry.id) + '">' +
          S.esc(entry.type || "setting") + " · " + S.esc(String(entry.id || "").split("/").pop() || entry.id) + "</option>").join("")
      : '<option value="">No presets available</option>';
    $("generate-preset").disabled = entries.length === 0;
    $("generate-load-preset").disabled = entries.length === 0;
  }

  async function loadPreset() {
    if (!state.selectedModel || !$("generate-preset").value) return;
    const modelType = state.selectedModel;
    const request = state.request;
    const before = currentSettings();
    $("generate-load-preset").disabled = true;
    try {
      const settings = await S.api("api/models/" + encodeURIComponent(modelType) +
        "/settings?setting_id=" + encodeURIComponent($("generate-preset").value));
      if (state.request !== request) return;
      // A preset is stored merged with factory defaults, so "what the preset
      // changes" is the set of keys whose value differs from those defaults.
      // Applying only those keys keeps the user's unrelated edits alive.
      const defaults = (state.detail && state.detail.defaults) || {};
      const changed = Object.keys(settings).filter((key) => {
        const definition = state.params.byKey[key];
        return !P.valuesEqual(settings[key], defaults[key], definition && definition.step);
      });
      const next = Object.assign({}, before);
      (changed.length ? changed : Object.keys(settings)).forEach((key) => { next[key] = settings[key]; });
      state.params.replaceSettings(next);
      syncPromptFields();
      renderInspector();
      syncSlots();
      syncJson(true);
      setStatus("Preset loaded · edits are local until submitted");
      const named = (changed.length ? changed : []).slice(0, 8).join(", ");
      showNotice({
        title: changed.length
          ? "Preset changed " + changed.length + " parameter" + (changed.length === 1 ? "" : "s") + ""
          : "Preset applied",
        text: (named ? named + (changed.length > 8 ? "…" : "") + ". " : "") +
          "Your other edits were kept. Nothing outside the preset was touched.",
        revert: true,
        droppable: false
      });
      state.notice.revertSettings = before;
    } catch (error) {
      if (state.request === request) S.toast(error.message, true);
    } finally {
      if (state.request === request) $("generate-load-preset").disabled = !$("generate-preset").value;
    }
  }

  function revertToSnapshot(snapshot) {

    if (!snapshot || !state.params) return;
    state.params.replaceSettings(snapshot);
    syncPromptFields();
    renderInspector();
    syncSlots();
    syncJson(true);
    showNotice(null);
    setStatus("Previous settings restored");
  }

  // ---------------------------------------------------------------------
  // reset
  // ---------------------------------------------------------------------
  function resetAll() {
    if (!state.params) return;
    state.params.resetAll();
    syncPromptFields();
    renderInspector();
    syncSlots();
    syncJson(true);
    setStatus("Reset to the model defaults");
  }

  // ---------------------------------------------------------------------
  // submit
  // ---------------------------------------------------------------------
  async function submit() {
    if (!state.detail || !state.params || $("generate-submit").disabled) return;
    const detail = state.detail;
    const settings = currentSettings();
    if (!settings || typeof settings !== "object" || Array.isArray(settings)) {
      return S.toast("Settings must be a JSON object.", true);
    }
    if (settings.model_type && settings.model_type !== state.selectedModel) {
      return S.toast("To change model_type, pick the model from the list first.", true);
    }
    settings.model_type = state.selectedModel;
    settings.prompt = $("generate-prompt").value;
    if ($("generate-negative").value.trim()) settings.negative_prompt = $("generate-negative").value;
    else delete settings.negative_prompt;
    $("generate-submit").disabled = true;
    try {
      await S.api("api/jobs", { method: "POST", body: JSON.stringify({ settings }) });
      S.toast("Task submitted to the native WanGP queue.");
      // the preview area is the newest-result window: refresh it so a finished
      // task shows up without leaving the screen
      if (window.WanGPStudioPreview) window.WanGPStudioPreview.refresh();
      if (state.detail === detail && S.getView() === "generate") {
        setStatus("Submitted · watch progress in Queue");
        S.setView("queue");
      } else S.refreshTasks();
    } catch (error) {
      S.toast(error.message, true);
    } finally {
      if (state.detail === detail) $("generate-submit").disabled = false;
    }
  }

  // ---------------------------------------------------------------------
  // advanced attachments (any remaining native ATTACHMENT_KEY)
  // ---------------------------------------------------------------------
  const ADVANCED_KEYS = [
    "image_start", "image_end", "image_refs", "image_mask",
    "video_guide2", "video_guide3", "video_mask",
    "audio_guide2", "audio_guide3", "custom_guide"
  ];

  function updateAdvancedValue() {
    const key = $("generate-advanced-key").value;
    const value = currentSettings()[key];
    $("generate-advanced-value").textContent = value ? P.baseName(value) : "not set";
    $("generate-advanced-clear").hidden = !value;
  }

  function renderAdvancedAttachments() {
    const section = $("generate-advanced");
    section.hidden = false;
    $("generate-advanced-key").innerHTML = ADVANCED_KEYS.map((key) =>
      '<option value="' + key + '">' + key + "</option>").join("");
    updateAdvancedValue();
  }

  function bindAdvancedAttachments() {
    $("generate-advanced-key").addEventListener("change", updateAdvancedValue);
    $("generate-advanced-pick").addEventListener("click", () => $("generate-advanced-file").click());
    $("generate-advanced-file").addEventListener("change", async () => {
      const file = $("generate-advanced-file").files && $("generate-advanced-file").files[0];
      if (!file) return;
      try {
        // Same shared uploader as the role slots: validation and the media id for
        // a preview come from one place.
        const media = await M.upload(file);
        state.params.setValue($("generate-advanced-key").value, media.path);
        syncJson();
        updateAdvancedValue();
        setStatus("Input attached · edits are local until submitted");
      } catch (error) {
        setStatus("Upload failed");
        S.toast(error.message, true);
      } finally {
        $("generate-advanced-file").value = "";
      }
    });
    $("generate-advanced-clear").addEventListener("click", () => {
      delete state.params.settings[$("generate-advanced-key").value];
      syncJson();
      updateAdvancedValue();
      setStatus("Unsaved edits");
    });
  }

  // ---------------------------------------------------------------------
  // wiring
  // ---------------------------------------------------------------------
  function activate() {
    state.models = S.getModels();
    renderModels();
    if (state.detail) {
      renderModelSummary();
      syncSlots();
    }
  }

  function bind() {
    $("generate-model-search").addEventListener("input", (event) => { state.query = event.target.value; renderModels(); });
    $("generate-model-filters").addEventListener("click", (event) => {
      const button = event.target.closest("[data-filter]");
      if (!button) return;
      state.filter = button.dataset.filter;
      $("generate-model-filters").querySelectorAll(".filter-chip").forEach((chip) =>
        chip.classList.toggle("selected", chip === button));
      renderModels();
    });
    $("generate-load-preset").addEventListener("click", loadPreset);
    $("generate-submit").addEventListener("click", submit);
    $("generate-model-card").addEventListener("click", () => {
      const pop = $("generate-model-pop");
      const willOpen = pop.hidden;
      pop.hidden = !willOpen;
      $("generate-model-card").setAttribute("aria-expanded", willOpen ? "true" : "false");
      if (willOpen) {
        renderModels();
        $("generate-model-search").focus();
      }
    });
    document.addEventListener("click", (event) => {
      if (!$("generate-model-pop").hidden && !event.target.closest(".model-panel")) closeModelPop();
      if (!$("generate-submit-options").hidden && !event.target.closest(".split-run")) closeRunMenu();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      closeModelPop();
      closeRunMenu();
    });
    $("generate-prompt-copy").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText($("generate-prompt").value || "");
        S.toast("Prompt copied");
      } catch (error) {
        S.toast("Could not copy the prompt", true);
      }
    });
    $("generate-prompt-gear").addEventListener("click", () => {
      const field = document.querySelector('#generate-inspector .ctl-field[data-field="prompt_enhancer"]');
      if (!field) {
        S.toast("This model has no prompt enhancer setting");
        return;
      }
      field.scrollIntoView({ block: "center", behavior: "smooth" });
      const control = field.querySelector("select, input, button");
      if (control) control.focus();
    });
    $("generate-submit-menu").addEventListener("click", (event) => {
      event.stopPropagation();
      const menu = $("generate-submit-options");
      menu.hidden = !menu.hidden;
      $("generate-submit-menu").setAttribute("aria-expanded", menu.hidden ? "false" : "true");
    });
    $("generate-submit-options").addEventListener("click", (event) => {
      const item = event.target.closest("[data-run-action]");
      if (!item) return;
      closeRunMenu();
      const action = item.dataset.runAction;
      if (action === "submit") $("generate-submit").click();
      else if (action === "reset") $("generate-reset-all").click();
      else if (action === "queue") $("nav-queue").click();
    });
    $("generate-prompt").addEventListener("input", (event) => { setPrompt("prompt", event.target.value); updatePromptMeta(); });
    $("generate-negative").addEventListener("input", (event) => { setPrompt("negative_prompt", event.target.value); updatePromptMeta(); });
    $("generate-format-json").addEventListener("click", () => {
      try {
        $("generate-settings-json").value = JSON.stringify(JSON.parse($("generate-settings-json").value), null, 2);
        showJsonError("");
      } catch (error) { S.toast(error.message, true); }
    });
    const json = $("generate-settings-json");
    json.addEventListener("focus", () => { state.jsonFocused = true; });
    json.addEventListener("blur", () => { state.jsonFocused = false; applyJsonText(json.value); });
    json.addEventListener("input", onJsonInput);
    $("generate-reset-all").addEventListener("click", resetAll);
    $("generate-notice-drop").addEventListener("click", dropConflicts);
    $("generate-notice-revert").addEventListener("click", () => {
      const notice = state.notice || {};
      if (notice.revertSettings) revertToSnapshot(notice.revertSettings);
      else revertModel();
    });
    $("generate-notice-dismiss").addEventListener("click", () => showNotice(null));
  }

  bindAdvancedAttachments();
  bind();

  window.WanGPStudioGenerate = {
    activate,
    // Models page deep link: open Generate with a model already selected
    preset: (modelType) => { activate(); selectModel(modelType); },
    applyInputPath,
    // exposed for the static/e2e suites
    currentSettings: () => currentSettings(),
    schema: () => state.schema
  };
})();
