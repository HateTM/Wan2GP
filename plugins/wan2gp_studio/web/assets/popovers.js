// WanGP Studio 1.7 - floating system/help popovers (ST17-17).
//
// The resource panel opens over the workspace from the GPU chip, never reflows
// layout, and closes on Escape, on the close button or by pressing the chip
// again. Values come from the same read-only telemetry endpoint the Resources
// view uses; anything the API does not provide is shown as "unavailable" rather
// than invented.
//
// Polling cost is bounded: 2 s only while the panel is open, and one 15 s
// refresh for the chip label while the tab is visible.
(() => {
  "use strict";
  const S = window.WanGPStudio;
  if (!S) return;
  const $ = (id) => document.getElementById(id);

  const PANELS = {
    "gpu-chip": { panel: "system-popover", trigger: "gpu-chip" },
    "help-button": { panel: "help-popover", trigger: "help-button" }
  };

  const state = { open: null, timer: null, chipTimer: null };

  function text(id, value) {
    const element = $(id);
    if (element) element.textContent = value;
  }

  function setBar(id, percent) {
    const element = $(id);
    if (element) element.style.width = Math.max(0, Math.min(100, Number(percent) || 0)) + "%";
  }

  function fmtGb(megabytes) {
    return megabytes == null ? "—" : (megabytes / 1024).toFixed(1) + " GB";
  }

  function chipLabel(gpu) {
    if (!gpu || !gpu.available) return "GPU unavailable";
    const name = String(gpu.name || "GPU").replace(/^NVIDIA\s+/i, "").replace(/\s*\(.*\)$/, "");
    const short = name.length > 18 ? name.slice(0, 17) + "…" : name;
    const util = gpu.utilization_percent != null ? gpu.utilization_percent + "%" : "—";
    return short + " · " + util;
  }

  function renderSystem(snapshot) {
    const gpu = snapshot.gpu || {};
    const system = snapshot.system || {};
    const process = snapshot.process || {};

    text("gpu-chip-text", chipLabel(gpu));
    setBar("gpu-chip-bar", gpu.available ? gpu.utilization_percent : 0);

    if (gpu.available) {
      text("pop-gpu", gpu.utilization_percent != null ? gpu.utilization_percent + "%" : "unavailable");
      setBar("pop-gpu-bar", gpu.utilization_percent);
      text("pop-vram", fmtGb(gpu.vram_used_mb) + " / " + fmtGb(gpu.vram_total_mb) + " (" + (gpu.vram_percent == null ? "—" : gpu.vram_percent + "%") + ")");
      setBar("pop-vram-bar", gpu.vram_percent);
      const thermal = [];
      if (gpu.temperature_c != null) thermal.push(gpu.temperature_c + " °C");
      if (gpu.power_w != null) thermal.push(gpu.power_w + " W");
      if (gpu.fan_percent != null) thermal.push(gpu.fan_percent + "% fan");
      text("pop-thermal", thermal.length ? thermal.join(" · ") : "unavailable");
    } else {
      text("pop-gpu", gpu.source === "nvml-error" ? "NVML error" : "unavailable");
      setBar("pop-gpu-bar", 0);
      text("pop-vram", "unavailable");
      setBar("pop-vram-bar", 0);
      text("pop-thermal", "unavailable");
    }

    text("pop-ram", system.ram_used_mb == null ? "unavailable"
      : fmtGb(system.ram_used_mb) + " / " + fmtGb(system.ram_total_mb) + " (" + (system.ram_percent == null ? "—" : system.ram_percent + "%") + ")");
    setBar("pop-ram-bar", system.ram_percent);
    text("pop-cpu", system.cpu_percent == null ? "unavailable" : system.cpu_percent.toFixed(1) + "%");
    setBar("pop-cpu-bar", system.cpu_percent);
    const rss = process.rss_mb == null ? "" : " · Studio RSS " + Math.round(process.rss_mb) + " MB";
    text("pop-foot", (snapshot.timestamp ? "Updated " + new Date(snapshot.timestamp * 1000).toLocaleTimeString() : "Read-only telemetry from WanGP") + rss);
  }

  async function refreshSystem() {
    try {
      renderSystem(await S.api("api/telemetry"));
    } catch (error) {
      text("pop-foot", "Telemetry unavailable: " + error.message);
    }
  }

  function stopPolling() {
    if (state.timer) {
      window.clearInterval(state.timer);
      state.timer = null;
    }
  }

  function hideAll() {
    Object.values(PANELS).forEach(({ panel, trigger }) => {
      const element = $(panel);
      if (element) element.hidden = true;
      const button = $(trigger);
      if (button) button.setAttribute("aria-expanded", "false");
    });
    state.open = null;
    stopPolling();
  }

  function show(name) {
    hideAll();
    const config = PANELS[name];
    if (!config) return;
    const panel = $(config.panel);
    if (!panel) return;
    panel.hidden = false;
    state.open = name;
    $(config.trigger)?.setAttribute("aria-expanded", "true");
    const first = panel.querySelector("button");
    if (first) first.focus();
    if (name === "gpu-chip") {
      refreshSystem();
      state.timer = window.setInterval(refreshSystem, 2000);
    }
  }

  function toggle(name) {
    if (state.open === name) hideAll();
    else show(name);
  }

  Object.keys(PANELS).forEach((name) => {
    const button = $(name);
    if (!button) return;
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      toggle(name);
    });
  });

  ["system-popover-close", "help-popover-close"].forEach((id) => {
    const button = $(id);
    if (button) button.addEventListener("click", hideAll);
  });

  document.addEventListener("click", (event) => {
    if (!state.open) return;
    if (event.target.closest(".system-popover")) return;
    if (event.target.closest("#gpu-chip, #help-button")) return;
    hideAll();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.open) {
      hideAll();
      const trigger = PANELS[state.open] ? PANELS[state.open].trigger : null;
      if (trigger) $(trigger)?.focus();
    }
  });

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopPolling();
    else if (state.open === "gpu-chip") {
      refreshSystem();
      state.timer = window.setInterval(refreshSystem, 2000);
    }
  });

  // The chip keeps a recent reading without polling hard.
  function chipTick() {
    if (!document.hidden && state.open !== "gpu-chip") refreshSystem();
  }
  refreshSystem();
  state.chipTimer = window.setInterval(chipTick, 15000);

  window.WanGPStudioPopovers = {
    open: (name) => show(name),
    close: hideAll,
    refresh: refreshSystem
  };
})();
