// WanGP Studio 1.7 - bottom media dock (ST17-17).
//
// A collapsed strip at the very bottom of the window. Expanding it loads a small
// recent-media window (24 items, one request) and shows it as a filmstrip; items
// open in the Media Center lightbox. No polling: the strip refreshes when it is
// expanded or when the Gallery reports a change.
(() => {
  "use strict";
  const S = window.WanGPStudio;
  if (!S) return;
  const $ = (id) => document.getElementById(id);

  const state = { expanded: false, items: [], loadedAt: 0, busy: false };

  function thumbnail(item) {
    return "api/media/" + encodeURIComponent(item.id) + "/thumbnail";
  }

  function render() {
    const body = $("media-dock-body");
    const count = $("media-dock-count");
    if (!body || !count) return;
    count.hidden = state.items.length === 0;
    count.textContent = String(state.items.length);
    if (!state.items.length) {
      body.innerHTML = '<span class="dock-empty">No results yet. Generated media appears here.</span>' +
        '<button class="button button-quiet dock-open">Open Media Center</button>';
    } else {
      body.innerHTML = state.items.map((item) =>
        '<button class="dock-item" data-media="' + S.esc(item.id) + '" title="' + S.esc(item.name || "") +
        '" style="background-image:url(\'' + S.esc(thumbnail(item)) + '\')"><span>' + S.esc(item.name || "") + "</span></button>"
      ).join("") + '<button class="button button-quiet dock-open">Open Media Center</button>';
    }
    body.querySelectorAll("[data-media]").forEach((button) => {
      button.addEventListener("click", () => {
        const item = state.items.find((entry) => entry.id === button.dataset.media);
        if (item && window.WanGPStudioGallery) window.WanGPStudioGallery.openResults([item]);
      });
    });
    const open = body.querySelector(".dock-open");
    if (open) open.addEventListener("click", () => S.setView("gallery"));
  }

  async function load() {
    if (state.busy) return;
    state.busy = true;
    try {
      const payload = await S.api("api/media?limit=24&sort=date_desc");
      state.items = Array.isArray(payload.items) ? payload.items : [];
      state.loadedAt = Date.now();
      render();
    } catch (error) {
      const body = $("media-dock-body");
      if (body) body.innerHTML = '<span class="dock-empty">Could not read media: ' + S.esc(error.message) + "</span>";
    } finally {
      state.busy = false;
    }
  }

  function setExpanded(next) {
    state.expanded = Boolean(next);
    const dock = $("media-dock");
    const toggle = $("media-dock-toggle");
    if (dock) dock.classList.toggle("expanded", state.expanded);
    if (toggle) toggle.setAttribute("aria-expanded", state.expanded ? "true" : "false");
    if (state.expanded && Date.now() - state.loadedAt > 5000) load();
  }

  function toggle() {
    setExpanded(!state.expanded);
  }

  const button = $("media-dock-toggle");
  if (button) button.addEventListener("click", toggle);

  window.WanGPStudioDock = {
    toggle,
    collapse: () => setExpanded(false),
    refresh: () => (state.expanded ? load() : Promise.resolve()),
    isExpanded: () => state.expanded
  };
})();
