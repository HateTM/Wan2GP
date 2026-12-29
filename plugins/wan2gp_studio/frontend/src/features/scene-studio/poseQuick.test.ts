import { expect, it } from "vitest";
import { bones, builtin, controlMapTarget, roles, templates } from "./poseQuick";

it("renders every builtin using the rig without WebGL", () => {
  expect(builtin.length).toBeGreaterThan(1);
  for (const pose of builtin) {
    expect(bones(pose).length).toBeGreaterThan(10);
    expect(bones(pose).every(b=>Number.isFinite(b.x1+b.y1+b.x2+b.y2))).toBe(true);
  }
  expect(templates.flat().every(role=>roles.includes(role))).toBe(true);
});

it("prefers raw control over a reference slot for the primary VACE pose", () => {
  const targets = ["image_refs", "image_guide"].map(key => ({
    target_key:key, applyMode:key, map_kinds:["pose"], video_prompt_type_patch:"V", label:key, note:"",
  }));
  expect(controlMapTarget(targets, "pose", false)?.target_key).toBe("image_guide");
  expect(controlMapTarget(targets, "pose", true)?.target_key).toBe("image_refs");
  expect(controlMapTarget(targets, "depth", false)).toBeUndefined();
});

it("chooses the real control map asset instead of the preview", async () => {
  const { chooseControlMap, isReferenceOnlyPose } = await import("./poseQuick");
  const targets = [
    { target_key:"image_guide", applyMode:"image_guide", map_kinds:["pose"], video_prompt_type_patch:"V", label:"guide", note:"" },
    { target_key:"image_refs", applyMode:"image_refs", map_kinds:["depth"], video_prompt_type_patch:"I", label:"refs", note:"" },
  ];
  const pose = { id:"md5", name:"Pose", preview:"preview-key", maps:{ pose:"pose-map-key", depth:"depth-map-key" } };
  expect(chooseControlMap(targets, pose, false)).toMatchObject({ mapKind:"pose", asset:"pose-map-key", target:{ target_key:"image_guide" } });
  expect(chooseControlMap(targets, pose, true)).toMatchObject({ mapKind:"depth", asset:"depth-map-key", target:{ target_key:"image_refs" } });
  expect(isReferenceOnlyPose(pose)).toBe(false);
  const referenceOnly = { id:"ref", name:"Ref", preview:"preview-key" };
  expect(isReferenceOnlyPose(referenceOnly)).toBe(true);
  expect(chooseControlMap(targets, referenceOnly, false)).toBeNull();
});
