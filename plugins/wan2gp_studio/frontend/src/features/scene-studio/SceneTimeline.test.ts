import { expect,it } from "vitest";
import { readMeta } from "./sceneMeta";
import { bind,distributePoses,moveBinding,reorderBinding,timeline,actions } from "./SceneTimeline";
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


it("reorders and distributes bindings for timeline editing",()=>{
  const refs=["a","b","c"].map(path=>({path,name:path}));
  const meta=readMeta(null,refs,null,[]);
  const [first,,third]=meta.references;
  expect(moveBinding(meta,first.id,1).references.map(r=>r.path)).toEqual(["b","a","c"]);
  expect(moveBinding(meta,first.id,-1).references.map(r=>r.path)).toEqual(["a","b","c"]);
  expect(reorderBinding(meta,third.id,first.id).references.map(r=>r.path)).toEqual(["c","a","b"]);
  const staged=bind(meta,first.id,{stageId:"secIntro"});
  const cross=reorderBinding(staged,first.id,third.id);
  expect(cross.references.map(r=>r.path)).toEqual(["a","b","c"]);
  expect(cross.references[0].stageId).toBeUndefined();
  const distributed=distributePoses(meta,["secIntro","secSex"]);
  expect(distributed.references).toEqual(meta.references);
  const poses=[0,1,2].map(i=>({id:"p"+i,path:"p"+i,enabled:true}));
  const distributedPoses=distributePoses({...meta,poses},["secIntro","secSex"]);
  expect(distributedPoses.poses.map(p=>p.stageId)).toEqual(["secIntro","secSex","secIntro"]);
});
