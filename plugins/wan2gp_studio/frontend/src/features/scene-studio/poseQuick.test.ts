import { expect, it } from "vitest";
import { bones, builtin, roles, templates } from "./poseQuick";

it("renders every builtin using the rig without WebGL", () => {
  expect(builtin.length).toBeGreaterThan(1);
  for (const pose of builtin) {
    expect(bones(pose).length).toBeGreaterThan(10);
    expect(bones(pose).every(b=>Number.isFinite(b.x1+b.y1+b.x2+b.y2))).toBe(true);
  }
  expect(templates.flat().every(role=>roles.includes(role))).toBe(true);
});
