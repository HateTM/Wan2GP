import { expect,it } from "vitest";
import { lift,type Point } from "./poseLift";
it("marks missing limbs and initializes confident joints",()=>{
  const points:Point[]=Array.from({length:18},()=>[0,0,0]);
  expect(lift(points).usable).toBe(false);
  points[5]=[0,0,1]; points[6]=[1,0,1]; points[7]=[1,1,1];
  const result=lift(points);
  expect(result.joints.shoulderL.z).toBeCloseTo(90);
  expect(result.joints.elbowL.x).toBeCloseTo(-90);
  expect(result.uncertain).toContain("kneeR");
  expect(result.uncertain).not.toContain("elbowL");
});
