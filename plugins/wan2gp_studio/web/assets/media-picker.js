// WanGP Studio 1.7 - shared media input helpers (ST17-08).
//
// One place that answers the three questions every media surface asks: which
// file kinds does this slot accept, is this file one of them, and what does the
// user see for a value it cannot preview. Generate's slots and the workflow's
// attachment picker both go through here, so the rules cannot drift apart.
(() => {
  "use strict";
  const S = window.WanGPStudio;
  if (!S) return;

  const ROLE_KEYS = { image: "image_guide", video: "video_guide", audio: "audio_guide" };
  const ACCEPT = { image: "image/*", video: "video/*", audio: "audio/*" };
  const EXTENSIONS = {
    image: [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".avif", ".tif", ".tiff"],
    video: [".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v", ".gif"],
    audio: [".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus"],
  };
  const ROLE_LABEL = { image: "Image", video: "Video", audio: "Audio" };
  const GLYPH = { image: "▣", video: "▶", audio: "♪" };

  function extensionOf(name) {
    const text = String(name || "").toLowerCase();
    const dot = text.lastIndexOf(".");
    return dot < 0 ? "" : text.slice(dot);
  }

  // MIME first (browsers fill it for picked files), extension as the fallback:
  // some pickers hand over an empty type, and .gif is legitimately either kind.
  function kindOf(file) {
    const type = String((file && file.type) || "").toLowerCase();
    const extension = extensionOf(file && (file.name || file.path));
    for (const kind of ["image", "video", "audio"]) {
      if (type.startsWith(kind + "/")) return kind;
    }
    for (const kind of ["image", "video", "audio"]) {
      if (EXTENSIONS[kind].indexOf(extension) >= 0) return kind;
    }
    return "";
  }

  function validate(role, file) {
    if (!file) return { ok: false, error: "No file selected." };
    const kind = kindOf(file);
    if (!kind) return { ok: false, error: "Unsupported file type: " + (file.name || "unknown") };
    const expected = ROLE_KEYS[role] ? role : "";
    if (expected && kind !== expected) {
      return {
        ok: false,
        error: "This slot takes " + ROLE_LABEL[expected].toLowerCase() + " files, but " +
          (file.name || "the file") + " is " + ROLE_LABEL[kind].toLowerCase() + ".",
      };
    }
    return { ok: true, kind: kind };
  }

  async function upload(file) {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch("api/media/upload", { method: "POST", body: form, credentials: "same-origin" });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Upload failed (" + response.status + ")");
    const item = body.item || {};
    if (!item.path) throw new Error("Upload did not return a file path");
    return {
      id: item.id || "",
      path: String(item.path),
      name: item.name || basename(item.path),
      size: item.size || file.size || 0,
      kind: item.kind || kindOf(file),
    };
  }

  function basename(path) {
    const text = String(path || "");
    if (!text) return "";
    return text.split(/[\\/]/).filter(Boolean).pop() || text;
  }

  function thumbUrl(id) {
    return id ? "api/media/" + encodeURIComponent(id) + "/thumbnail" : "";
  }

  function formatSize(bytes) {
    const value = Number(bytes) || 0;
    if (!value) return "";
    if (value < 1024 * 1024) return Math.max(1, Math.round(value / 1024)) + " KB";
    return (value / (1024 * 1024)).toFixed(1) + " MB";
  }

  function glyph(role) {
    return GLYPH[role] || "▣";
  }

  function label(role) {
    return ROLE_LABEL[role] || role;
  }

  function acceptFor(role) {
    return ACCEPT[role] || "";
  }

  function keyFor(role) {
    return ROLE_KEYS[role] || "";
  }

  window.WanGPStudioMedia = {
    ROLE_KEYS, ACCEPT, EXTENSIONS, ROLE_LABEL,
    validate, upload, kindOf, basename, thumbUrl, formatSize, glyph, label, acceptFor, keyFor,
  };
})();
