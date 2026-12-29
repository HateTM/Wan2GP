import { useState, type DragEvent } from "react";
import type { Binding, StudioSceneMetaV2 } from "./sceneMeta";
import { STAGE_USE, normalizeStageId } from "./sceneStages";
import type { FormState, FormValue, SceneStudioSchema, SchemaField } from "./types";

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

export function moveBinding(meta:StudioSceneMetaV2,id:string,delta:-1|1):StudioSceneMetaV2 {
  for (const key of ["poses","references"] as const) {
    const list=meta[key];
    const index=list.findIndex(b=>b.id===id);
    if(index<0) continue;
    const target=index+delta;
    if(target<0 || target>=list.length) return meta;
    const next=list.slice();
    [next[index],next[target]]=[next[target],next[index]];
    return {...meta,[key]:next};
  }
  return meta;
}

export function reorderBinding(meta:StudioSceneMetaV2,draggedId:string,targetId:string):StudioSceneMetaV2 {
  if(!draggedId || draggedId===targetId) return meta;
  const draggedInPoses=meta.poses.some(b=>b.id===draggedId);
  const targetInPoses=meta.poses.some(b=>b.id===targetId);
  const target=[...meta.poses,...meta.references].find(b=>b.id===targetId);
  if(!target) return meta;
  const dragged=[...meta.poses,...meta.references].find(b=>b.id===draggedId);
  if(draggedInPoses!==targetInPoses || dragged?.stageId!==target.stageId)
    return bind(meta,draggedId,{stageId:target.stageId});
  const key=draggedInPoses?"poses":"references";
  const list=meta[key];
  const from=list.findIndex(b=>b.id===draggedId);
  const to=list.findIndex(b=>b.id===targetId);
  if(from<0 || to<0) return meta;
  const next=list.slice();
  const [item]=next.splice(from,1);
  next.splice(to,0,item);
  return {...meta,[key]:next};
}

export function distributePoses(meta:StudioSceneMetaV2,stageIds:string[]):StudioSceneMetaV2 {
  const targets=stageIds.length?stageIds:actions.map(([id])=>id);
  return {...meta,poses:meta.poses.map((b,i)=>({...b,stageId:targets[i%targets.length]}))};
}

export function SceneTimeline({schema,meta,change,form,update,poseCount,onPickStagePose}:{
  schema:SceneStudioSchema; meta:StudioSceneMetaV2; change:(meta:StudioSceneMetaV2)=>void;
  form:FormState; update:(id:string,value:FormValue)=>void;
  poseCount?:number; onPickStagePose?:(stageId:string)=>void;
}) {
  const stages=timeline(schema,meta);
  const [past,setPast]=useState<StudioSceneMetaV2[]>([]);
  const [future,setFuture]=useState<StudioSceneMetaV2[]>([]);
  const apply=(next:StudioSceneMetaV2)=>{setPast([...past.slice(-39),meta]);setFuture([]);change(next);};
  const undo=()=>{if(!past.length)return;change(past[past.length-1]);setPast(past.slice(0,-1));setFuture([meta,...future]);};
  const redo=()=>{if(!future.length)return;change(future[0]);setFuture(future.slice(1));setPast([...past,meta]);};
  const activeStages=actions
    .filter(([id])=>Boolean(form[STAGE_USE[normalizeStageId(id)]]))
    .map(([id])=>id);
  const poseIds=new Set(meta.poses.map(b=>b.id));
  const primaryPoseId=meta.poses.find(b=>b.enabled)?.id ?? meta.poses[0]?.id;
  const dropStage=(stageId:string,e:DragEvent)=>{
    e.preventDefault();
    const key=e.dataTransfer.getData("application/x-scene-binding");
    if(key) apply(bind(meta,key,{stageId:stageId||undefined}));
  };
  const dropRow=(targetId:string,e:DragEvent)=>{
    e.preventDefault();e.stopPropagation();
    const key=e.dataTransfer.getData("application/x-scene-binding");
    if(!key || key===targetId) return;
    apply(reorderBinding(meta,key,targetId));
  };
  return <details className="scene-library scene-timeline">
    <summary>Timeline · {meta.poses.length} + {meta.references.length}</summary>
    <div className="scene-timeline-tools">
      <button type="button" disabled={!past.length} onClick={undo} title="Undo">Undo</button>
      <button type="button" disabled={!future.length} onClick={redo} title="Redo">Redo</button>
      <button type="button" disabled={!meta.poses.length}
        onClick={()=>apply(distributePoses(meta,activeStages))}>Distribute poses</button>
      <span className="muted" data-testid="scene-timeline-pose-count">Poses: {poseCount ?? meta.poses.length}</span>
    </div>
    <div className="scene-timeline-columns">
      {stages.map(({id,name,field,rows})=>{
        const useId=id?STAGE_USE[normalizeStageId(id)]:undefined;
        const active=useId?Boolean(form[useId]):false;
        const poseRows=rows.filter(b=>poseIds.has(b.id));
        const refRows=rows.filter(b=>!poseIds.has(b.id));
        const value=field?String(form[field.id]??""):"";
        const filled=rows.length>0 || Boolean(field && value && value!=="undef");
        return <section className={`scene-library scene-timeline-stage${active?" is-active":""}`}
          style={{minWidth:190,maxWidth:230}} key={id}
          data-testid={`scene-timeline-stage-${id||"unassigned"}`}
          onDragOver={e=>e.preventDefault()} onDrop={e=>dropStage(id,e)}>
          {id?<input aria-label={"Stage "+id} maxLength={70} value={name}
            onChange={e=>apply({...meta,names:{...meta.names,[id]:e.target.value}})}/>:name}
          {id && <div className="scene-stage-status" data-testid={`scene-stage-status-${id}`}
            data-filled={filled?"true":"false"} data-active={active?"true":"false"}>
            {useId && <label><input type="checkbox" aria-label={`Stage ${id} active`} checked={active}
              onChange={e=>update(useId,e.target.checked)}/> active</label>}
            <span className="scene-stage-pose-count">{poseRows.length?"Pose "+poseRows.length:""}</span>
            <span className="scene-stage-ref-count">{refRows.length?"Ref "+refRows.length:""}</span>
            <span className="scene-stage-filled">{filled?"Filled":"Empty"}</span>
          </div>}
          {id && onPickStagePose && <button type="button" className="btn btn-xs btn-quiet scene-stage-pick"
            data-testid={`scene-stage-pick-${id}`} onClick={()=>onPickStagePose(id)}
            title="Выбрать позу из библиотеки для этапа">Поза для этапа</button>}
          {id && (field?<select style={{maxWidth:"100%"}} aria-label={field.id} value={value}
            onChange={e=>update(field.id,e.target.value)}>
            {[...(field.options??[]),...(field.groups??[]).flatMap(g=>g.options)].map((o,i)=><option key={i} value={o.value}>{o.label}</option>)}
          </select>:<p role="alert">Missing H3 field</p>)}
          {rows.map(b=>{
            const isPose=poseIds.has(b.id);
            const list=isPose?meta.poses:meta.references;
            const index=list.findIndex(item=>item.id===b.id);
            const label=b.path.split(/[\\/]/).pop() ?? b.path;
            const primary=isPose && b.id===primaryPoseId;
            return <div key={b.id} draggable
              className={`scene-binding${b.enabled?"":" is-disabled"}${primary?" is-primary":""}`}
              data-testid={`scene-binding-${b.id}`}
              onDragStart={e=>{e.stopPropagation();e.dataTransfer.setData("application/x-scene-binding",b.id);}}
              onDragOver={e=>e.preventDefault()}
              onDrop={e=>dropRow(b.id,e)}>
              <label style={{overflowWrap:"anywhere"}}><input type="checkbox" checked={b.enabled}
                aria-label={`Enable ${label}`}
                onChange={e=>apply(bind(meta,b.id,{enabled:e.target.checked}))}/>
                {isPose?(primary?"Pose · primary":"Pose"):"Ref"} · {label} {b.subject} {b.roles?.join(", ")}
              </label>
              <div className="scene-binding-actions">
                <button type="button" className="btn btn-xs btn-quiet" aria-label={`Move ${label} up`}
                  data-testid={`scene-binding-up-${b.id}`} disabled={index<=0}
                  onClick={()=>apply(moveBinding(meta,b.id,-1))}>↑</button>
                <button type="button" className="btn btn-xs btn-quiet" aria-label={`Move ${label} down`}
                  data-testid={`scene-binding-down-${b.id}`} disabled={index<0 || index>=list.length-1}
                  onClick={()=>apply(moveBinding(meta,b.id,1))}>↓</button>
                <select aria-label="Move to stage" style={{maxWidth:"100%"}} value={b.stageId??""}
                  onChange={e=>apply(bind(meta,b.id,{stageId:e.target.value||undefined}))}>
                  {stages.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
            </div>;
          })}
        </section>;
      })}
    </div>
  </details>;
}
