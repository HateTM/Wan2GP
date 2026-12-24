// WanGP Studio 1.7 - generation preview (ST17-17).
//
// The large right-hand area of the generation screen: the newest results of the
// running Studio, filtered by kind, played in place, with a filmstrip. It reads
// the same media index the Media Center uses and never keeps more than one
// page of results in memory. Worlds are not embedded - they open in the native
// Worlds gallery, and the panel says so instead of pretending otherwise.
(() => {
  "use strict";
  const S = window.WanGPStudio;
  if (!S) return;
  const $ = (id) => document.getElementById(id);

  const KIND_LABEL = { image: "Image", video: "Video", audio: "Audio", world: "World" };
  const state = { items: [], kind: "all", selected: null, loadedAt: 0, busy: false, modelKinds: [] };

  function fileUrl(item) {
    return "api/media/" + encodeURIComponent(item.id) + "/file";
  }

  function thumbUrl(item) {
    return "api/media/" + encodeURIComponent(item.id) + "/thumbnail";
  }

  function visibleItems() {
    if (state.kind === "all") return state.items;
    return state.items.filter((item) => item.kind === state.kind);
  }

  function kinds() {
    const present = [];
    state.items.forEach((item) => {
      if (item.kind && present.indexOf(item.kind) < 0) present.push(item.kind);
    });
    return present;
  }

  function renderTabs() {
    const host = $("preview-kinds");
    if (!host) return;
    const present = kinds();
    const options = [{ id: "all", label: "All" }].concat(present.map((kind) => ({ id: kind, label: KIND_LABEL[kind] || kind })));
    host.innerHTML = options.map((option) =>
      '<button type="button" role="tab" class="preview-kind' + (state.kind === option.id ? " selected" : "") +
      '" data-kind="' + S.esc(option.id) + '" aria-selected="' + (state.kind === option.id ? "true" : "false") + '">' +
      S.esc(option.label) + "</button>").join("");
    host.querySelectorAll("[data-kind]").forEach((button) => {
      button.addEventListener("click", () => {
        state.kind = button.dataset.kind;
        state.selected = null;
        render();
      });
    });
  }

  function stageMarkup(item) {
    if (!item) {
      return '<div class="preview-empty" id="preview-empty"><strong>No result yet</strong>' +
        "<span>Generate a clip and it appears here — the newest results of this Studio.</span></div>";
    }
    if (item.kind === "video") {
      return '<video class="preview-media" id="preview-video" controls playsinline preload="metadata" src="' +
        S.esc(fileUrl(item)) + '"></video>';
    }
    if (item.kind === "audio") {
      return '<div class="preview-audio"><div class="preview-audio-art" style="background-image:url(\'' +
        S.esc(thumbUrl(item)) + '\')"></div><audio class="preview-media" id="preview-audio" controls src="' +
        S.esc(fileUrl(item)) + '"></audio></div>';
    }
    if (item.kind === "world") {
      return '<div class="preview-world" style="background-image:url(\'' + S.esc(thumbUrl(item)) + '\')">' +
        '<div class="preview-world-note"><strong>' + S.esc(item.name || "World") + "</strong>" +
        "<span>Worlds open in the native Worlds gallery.</span>" +
        '<button type="button" class="button button-quiet preview-world-open">Open Worlds gallery</button></div></div>';
    }
    return '<img class="preview-media" id="preview-image" alt="' + S.esc(item.name || "Result") +
      '" src="' + S.esc(fileUrl(item)) + '">';
  }

  function facts(item) {
    if (!item) return "";
    const parts = [];
    parts.push(KIND_LABEL[item.kind] || item.kind || "media");
    if (item.width && item.height) parts.push(item.width + "×" + item.height);
    if (item.duration) parts.push(Math.round(item.duration) + "s");
    if (item.size) parts.push((item.size / (1024 * 1024)).toFixed(1) + " MB");
    if (item.model) parts.push(String(item.model));
    return parts.filter(Boolean).join(" · ");
  }

  function renderStage() {
    const stage = $("preview-stage");
    if (!stage) return;
    const items = visibleItems();
    const item = state.selected && items.indexOf(state.selected) >= 0 ? state.selected : items[0];
    state.selected = item || null;
    stage.innerHTML = stageMarkup(item);
    const name = $("preview-name");
    if (name) name.textContent = item ? (item.name || "") : "";
    const meta = $("preview-facts");
    if (meta) meta.textContent = facts(item);
    const worlds = stage.querySelector(".preview-world-open");
    if (worlds) worlds.addEventListener("click", () => S.setView("gallery"));
  }

  function renderStrip() {
    const strip = $("preview-strip");
    if (!strip) return;
    const items = visibleItems().slice(0, 24);
    strip.innerHTML = items.map((item) =>
      '<button type="button" class="preview-thumb' + (item === state.selected ? " selected" : "") +
      '" data-media="' + S.esc(item.id) + '" title="' + S.esc(item.name || "") +
      '" aria-label="' + S.esc((KIND_LABEL[item.kind] || "media") + " " + (item.name || "")) +
      '" style="background-image:url(\'' + S.esc(thumbUrl(item)) + '\')"></button>').join("");
    strip.querySelectorAll("[data-media]").forEach((button) => {
      button.addEventListener("click", () => {
        state.selected = state.items.find((item) => item.id === button.dataset.media) || null;
        render();
      });
    });
    strip.hidden = items.length === 0;
  }

  function render() {
    renderTabs();
    renderStage();
    renderStrip();
  }

  async function load() {
    if (state.busy) return;
    state.busy = true;
    try {
      const payload = await S.api("api/media?limit=24&sort=date_desc");
      state.items = Array.isArray(payload.items) ? payload.items : [];
      state.loadedAt = Date.now();
      // keep the filter usable when the previous kind has no items any more
      if (state.kind !== "all" && !state.items.some((item) => item.kind === state.kind)) state.kind = "all";
      render();
    } catch (error) {
      const stage = $("preview-stage");
      if (stage) stage.innerHTML = '<div class="preview-empty"><strong>Media unavailable</strong><span>' + S.esc(error.message) + "</span></div>";
    } finally {
      state.busy = false;
    }
  }

  function setKind(kind) {
    state.kind = kind || "all";
    state.selected = null;
    render();
  }

  // The generation screen calls this after a task completes, and on activate.
  function refresh() {
    return load();
  }

  function activate() {
    if (Date.now() - state.loadedAt < 5000) return render();
    load();
  }

  const openGallery = $("preview-open-gallery");
  if (openGallery) openGallery.addEventListener("click", () => S.setView("gallery"));

  render();
  window.WanGPStudioPreview = {
    activate,
    refresh,
    setKind,
    kind: () => state.kind
  };
})();
