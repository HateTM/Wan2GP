import { expect,it } from "vitest";
import { readMeta } from "./sceneMeta";
import { bind,timeline,actions } from "./SceneTimeline";
import type { SceneStudioSchema } from "./types";
import schema from "../../../../scene_studio/schema.json";

it("maps existing H3 controls without reordering references",()=>{
  const refs=["a","b"].map(path=>({path,name:path}));
  const meta=readMeta(null,refs,null,[]);
  const next=bind(meta,meta.references[1].id,{stageId:actions[0][0]});
  expect(next.references.map(r=>r.path)).toEqual(["a","b"]);
  const stages=timeline(schema as unknown as SceneStudioSchema,next);
  expect(stages[1].rows[0].path).toBe("b");
  expect(stages.slice(1).map(s=>s.field?.id)).toEqual(actions.map(a=>a[1]));
});
