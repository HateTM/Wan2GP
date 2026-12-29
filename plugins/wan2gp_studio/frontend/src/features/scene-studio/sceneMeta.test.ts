import { expect, it } from "vitest";
import { projectScene, readMeta } from "./sceneMeta";
import type { ScenePoseState } from "./types";
const refs = ["a","b"].map(path => ({path, name:path}));
const pose = {path:"p", record:{version:1}} as ScenePoseState;
const extra = {...pose,path:"q"};
it("preserves legacy payload and identities through serialization and reorder", () => {
  const meta = readMeta(undefined,refs,pose,[extra]);
  expect(projectScene(meta,refs,pose,[extra])).toEqual({refs,pose,extraPoses:[extra]});
  const restored = readMeta(JSON.parse(JSON.stringify(meta)),[...refs].reverse(),pose,[extra]);
  expect(restored.references[1].id).toBe(meta.references[0].id);
  expect(restored.poses).toEqual(meta.poses);
});
it("promotes active poses without exporting editor metadata", () => {
  const meta = readMeta(null,refs,pose,[extra]);
  meta.poses[0].enabled = false;
  meta.references[0].roles = ["face"];
  expect(projectScene(meta,refs,pose,[extra])).toEqual({refs,pose:extra,extraPoses:[]});
});
