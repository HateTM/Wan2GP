import { useState } from "react";
import type { Binding, StudioSceneMetaV2 } from "./sceneMeta";
import type { FormState, SceneStudioSchema, SchemaField } from "./types";

export const actions = [
  ["secIntro","introDo"],["secTease","teaseDo"],["secHj","hjPos"],
  ["secBj","bjPos"],["secBreast","brKind"],["secSex","sxKind"],["secCum","cumWhere"],
] as const;

export interface SceneStageRecord {
  id:string;
  field?:SchemaField;
  name:string;
  rows:Binding[];
}

export function timeline(schema:SceneStudioSchema,meta:StudioSceneMetaV2):SceneStageRecord[] {
  const all=[...meta.poses,...meta.references];
  return [{id:"",name:"Unassigned",rows:all.filter(b=>!actions.some(([id])=>id===b.stageId))},
    ...actions.map(([id,key])=>{
      const section=schema.sections.find(s=>s.id===id);
      const fields=section?.blocks?.flatMap(b=>b.type==="controls"?b.items.flatMap(i=>i.fields):b.fields);
      return {id,name:meta.names?.[id] || section?.title || id,field:fields?.find(f=>f.id===key),
        rows:all.filter(b=>b.stageId===id)};
    })];
}

export function bind(meta:StudioSceneMetaV2,id:string,patch:Partial<Binding>) {
  const update=(b:Binding)=>b.id===id?{...b,...patch}:b;
  return {...meta,poses:meta.poses.map(update),references:meta.references.map(update)};
}

export function SceneTimeline({schema,meta,change,form,update}:{
  schema:SceneStudioSchema; meta:StudioSceneMetaV2; change:(meta:StudioSceneMetaV2)=>void;
  form:FormState; update:(id:string,value:string)=>void;
}) {
  const stages=timeline(schema,meta);
  const [past,setPast]=useState<StudioSceneMetaV2[]>([]);
  const [future,setFuture]=useState<StudioSceneMetaV2[]>([]);
  const apply=(next:StudioSceneMetaV2)=>{setPast([...past.slice(-39),meta]);setFuture([]);change(next);};
  return <details className="scene-library">
    <summary>Timeline · {meta.poses.length} + {meta.references.length}</summary>
    <button disabled={!past.length} onClick={()=>{change(past[past.length-1]);setPast(past.slice(0,-1));setFuture([meta,...future]);}}>Undo</button>
    <button disabled={!future.length} onClick={()=>{change(future[0]);setFuture(future.slice(1));setPast([...past,meta]);}}>Redo</button>
    <button disabled={!meta.poses.length} onClick={()=>apply({...meta,poses:meta.poses.map((b,i)=>({...b,stageId:actions[i%actions.length][0]}))})}>Distribute poses</button>
    <div style={{display:"flex",gap:8,overflowX:"auto"}}>
      {stages.map(({id,name,field,rows})=><section className="scene-library" style={{minWidth:190,maxWidth:230}} key={id}
        onDragOver={e=>e.preventDefault()} onDrop={e=>{
          e.preventDefault();
          const key=e.dataTransfer.getData("application/x-scene-binding");
          if(key) apply(bind(meta,key,{stageId:id||undefined}));
        }}>
        {id?<input aria-label={"Stage "+id} maxLength={70} value={name}
          onChange={e=>apply({...meta,names:{...meta.names,[id]:e.target.value}})}/>:name}
        {id && (field?<select style={{maxWidth:"100%"}} aria-label={field.id} value={String(form[field.id]??"")}
          onChange={e=>update(field.id,e.target.value)}>
          {[...(field.options??[]),...(field.groups??[]).flatMap(g=>g.options)].map((o,i)=><option key={i} value={o.value}>{o.label}</option>)}
        </select>:<p role="alert">Missing H3 field</p>)}
        {rows.map(b=><div key={b.id} draggable onDragStart={e=>e.dataTransfer.setData("application/x-scene-binding",b.id)}>
          <label style={{overflowWrap:"anywhere"}}><input type="checkbox" checked={b.enabled}
            onChange={e=>apply(bind(meta,b.id,{enabled:e.target.checked}))}/>
            {meta.poses.includes(b)?"Pose":"Ref"} · {b.path.split(/[\\/]/).pop()} {b.subject} {b.roles?.join(", ")}
          </label>
          <select aria-label="Move to stage" style={{maxWidth:"100%"}} value={b.stageId??""}
            onChange={e=>apply(bind(meta,b.id,{stageId:e.target.value||undefined}))}>
            {stages.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>)}
      </section>)}
    </div>
  </details>;
}
