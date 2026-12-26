import { describe, expect, it } from "vitest";
import {
  MAX_UPLOAD_BYTES,
  addSlotPaths,
  availableExtraAttachmentKeys,
  computeMediaSlots,
  getSlotPaths,
  kindForAttachmentKey,
  kindOfMedia,
  removeSlotPathAt,
  setSlotPaths,
  validateMediaFile,
} from "../mediaRoles";

describe("mediaRoles size and MIME/extension rules", () => {
  it("rejects files strictly larger than 512 MiB and accepts the exact boundary", () => {
    expect(MAX_UPLOAD_BYTES).toBe(512 * 1024 * 1024);
    expect(MAX_UPLOAD_BYTES).toBe(536870912);
    const tooBig = { name: "big.png", type: "image/png", size: MAX_UPLOAD_BYTES + 1 };
    expect(validateMediaFile(tooBig, "image").ok).toBe(false);
    const exact = { name: "exact.png", type: "image/png", size: MAX_UPLOAD_BYTES };
    expect(validateMediaFile(exact, "image").ok).toBe(true);
  });

  it("classifies .gif as image like the server, even with a video MIME type", () => {
    const imageGif = { name: "anim.gif", type: "image/gif", size: 1024 };
    expect(kindOfMedia(imageGif)).toBe("image");
    expect(validateMediaFile(imageGif, "image").ok).toBe(true);
    expect(validateMediaFile(imageGif, "audio").ok).toBe(false);

    const bareGif = { name: "bare.gif", type: "", size: 1024 };
    expect(kindOfMedia(bareGif)).toBe("image");
    expect(validateMediaFile(bareGif, "image").ok).toBe(true);
    expect(validateMediaFile(bareGif, "video").ok).toBe(false);

    const octetGif = { name: "octet.gif", type: "application/octet-stream", size: 50 };
    expect(kindOfMedia(octetGif)).toBe("image");

    const videoGif = { name: "clip.gif", type: "video/gif", size: 50 };
    expect(kindOfMedia(videoGif)).toBe("image");
    expect(validateMediaFile(videoGif, "image").ok).toBe(true);
    expect(validateMediaFile(videoGif, "video").ok).toBe(false);
  });

  it("uses MIME before extension and extension fallback for empty MIME", () => {
    expect(kindOfMedia({ name: "renamed.png", type: "video/mp4" })).toBe("video");
    expect(kindOfMedia({ name: "sound.MP3", type: "" })).toBe("audio");
    expect(kindOfMedia({ name: "movie.mkv", type: "" })).toBe("video");
    expect(kindOfMedia({ name: "script.exe", type: "" })).toBe("");
    expect(validateMediaFile({ name: "script.exe", type: "", size: 10 }, "any").ok).toBe(false);
  });

  it("maps attachment keys to expected media kinds", () => {
    expect(kindForAttachmentKey("image_start")).toBe("image");
    expect(kindForAttachmentKey("video_guide2")).toBe("video");
    expect(kindForAttachmentKey("audio_guide3")).toBe("audio");
    expect(kindForAttachmentKey("replace_voice_sample")).toBe("audio");
    expect(kindForAttachmentKey("custom_guide")).toBe("any");
  });
});

describe("computeMediaSlots & image_refs list handling", () => {
  it("derives start/end/ref/guide slots from metadata.media_inputs and filled settings", () => {
    const detail = {
      metadata: {
        inputs: ["text", "image"],
        media_inputs: {
          image: { start: true, end: true, reference: true, single_reference: false, mask: false, control: false },
        },
      },
      schema: { metadata: {} },
      defaults: { model_type: "m" },
    };
    const slots = computeMediaSlots(detail);
    expect(slots.map((slot) => slot.key)).toEqual(["image_start", "image_end", "image_refs"]);
    expect(slots.find((slot) => slot.key === "image_refs")?.multiple).toBe(true);

    const bareImageModel = {
      metadata: { inputs: ["text", "image"], media_inputs: { image: { start: false, reference: false } } },
      schema: { metadata: {} },
      defaults: {},
    };
    expect(computeMediaSlots(bareImageModel).map((slot) => slot.key)).toEqual(["image_guide"]);

    const withAudioAndStored = computeMediaSlots(
      { metadata: { inputs: ["text", "audio"] }, schema: {}, defaults: {} },
      { image_start: "/already/set.png" },
    );
    const keys = withAudioAndStored.map((slot) => slot.key);
    expect(keys).toContain("audio_guide");
    expect(keys).toContain("image_start");
  });

  it("keeps image_refs as a path array while single slots store a string", () => {
    let settings: Record<string, unknown> = { image_refs: "/single/string.png", studio_pose_camera: { x: 1 } };
    expect(getSlotPaths(settings, "image_refs")).toEqual(["/single/string.png"]);
    settings = addSlotPaths(settings, "image_refs", ["/ref2.png"]);
    expect(settings.image_refs).toEqual(["/single/string.png", "/ref2.png"]);
    settings = removeSlotPathAt(settings, "image_refs", 0);
    expect(settings.image_refs).toEqual(["/ref2.png"]);
    settings = removeSlotPathAt(settings, "image_refs", 0);
    expect("image_refs" in settings).toBe(false);
    expect(settings.studio_pose_camera).toEqual({ x: 1 });

    let single: Record<string, unknown> = {};
    expect(setSlotPaths(single, "image_start", [])).toBe(single);
    single = addSlotPaths(single, "image_start", ["/a.png"]);
    expect(single.image_start).toBe("/a.png");
    single = addSlotPaths(single, "image_start", ["/b.png"]);
    expect(single.image_start).toBe("/b.png");

    const extras = availableExtraAttachmentKeys(["image_start"]);
    expect(extras).not.toContain("image_start");
    expect(extras).toContain("custom_guide");
  });
});
