import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch, apiUrl, postJson } from "../../api/client";
import { lift, type Point } from "./poseLift";
import { builtin, bones, detectedPeople, isReferenceOnlyPose, metadataPeople, type QuickPose } from "./poseQuick";
import { STAGE_ORDER, normalizeStageId, poseMatchesStage } from "./sceneStages";

const url = "scene-studio/pose-libs";
interface Library { poses: QuickPose[]; revision: number }
type Batch = Library & {token:string};

function detailValues(pose: QuickPose): Array<[string,string]> {
  const values: Array<[string,string]> = [];
  if (pose.category) values.push(["Category", pose.category]);
  const people = metadataPeople(pose);
  if (people.length) values.push(["People", people.join(", ")]);
  if (pose.acts?.length) values.push(["Acts", pose.acts.join(", ")]);
  if (pose.stages?.length) values.push(["Stages", pose.stages.join(", ")]);
  if (pose.aliases?.length) values.push(["Aliases", pose.aliases.join(", ")]);
  if (pose.variants?.length) values.push(["Variants", pose.variants.join(", ")]);
  if (pose.pitfalls?.length) values.push(["Pitfalls", pose.pitfalls.join(", ")]);
  if (pose.danbooru?.length) values.push(["Danbooru", pose.danbooru.join(", ")]);
  if (pose.camera) values.push(["Camera", pose.camera]);
  if (pose.promptHint) values.push(["Prompt hint", pose.promptHint]);
  const maps = Object.keys(pose.maps ?? {});
  values.push(["Maps", maps.length ? maps.join(", ") : "reference only"]);
  if (pose.provenance) {
    if (pose.provenance.source) values.push(["Source", pose.provenance.source]);
    if (pose.provenance.licenseDeclared) values.push(["License", pose.provenance.licenseDeclared]);
    if (pose.provenance.licenseConcluded) values.push(["License concluded", pose.provenance.licenseConcluded]);
    if (pose.provenance.redistribution) values.push(["Redistribution", pose.provenance.redistribution]);
    if (pose.provenance.format) values.push(["Format", pose.provenance.format]);
    if (typeof pose.provenance.userProvided === "boolean") {
      values.push(["User provided", pose.provenance.userProvided ? "yes" : "no"]);
    }
  }
  return values;
}

export function PoseLibraryPanel({apply,disabled,stagePick="",onStagePickDone}:{
  apply:(pose:QuickPose,extra:boolean,stageId?:string)=>Promise<void>;
  disabled:boolean;
  stagePick?:string;
  onStagePickDone?:()=>void;
}) {
  const [open,setOpen] = useState(false);
  const [query,setQuery] = useState("");
  const [onlyStars,setOnlyStars] = useState(false);
  const [batch,setBatch] = useState<Batch>();
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [extra,setExtra] = useState(false);
  const [photo,setPhoto] = useState<QuickPose>();
  const [person,setPerson] = useState<Record<string,number>>({});
  const [offset,setOffset] = useState(0);
  const [category,setCategory] = useState("all");
  const [peopleFilter,setPeopleFilter] = useState("all");
  const [actFilter,setActFilter] = useState("all");
  const [stageFilter,setStageFilter] = useState("all");
  const [mapType,setMapType] = useState<"all"|"pose"|"depth"|"reference">("all");
  const [detailId,setDetailId] = useState("");
  const library = useQuery({queryKey:["pose-library"],queryFn:()=>apiFetch<Library>(url),enabled:open});
  const run = async (fn:()=>Promise<void>) => {
    setBusy(true); setError("");
    try { await fn(); } catch(e) { setError(String(e)); } finally { setBusy(false); }
  };
  useEffect(()=>{
    if(stagePick){setOpen(true);setStageFilter(normalizeStageId(stagePick) || "all");setOffset(0);}
    else setStageFilter("all");
  },[stagePick]);
  const allPoses = useMemo(
    ()=>[...(photo?[photo]:[]),...builtin,...(library.data?.poses ?? [])].filter(p=>!p.hidden),
    [photo,library.data],
  );
  const options = useMemo(()=>{
    const categories=new Set<string>(),people=new Set<string>(),acts=new Set<string>();
    for(const p of allPoses){
      if(p.category) categories.add(p.category);
      for(const value of metadataPeople(p)) people.add(value);
      for(const value of p.acts ?? []) acts.add(value);
    }
    return {
      categories:[...categories].sort(),
      people:[...people].sort(),
      acts:[...acts].sort(),
    };
  },[allPoses]);
  const needle = query.trim().toLowerCase();
  const poses = allPoses.filter(p =>
    (!onlyStars || p.favorite)
    && (category==="all" || p.category===category)
    && (peopleFilter==="all" || metadataPeople(p).includes(peopleFilter))
    && (actFilter==="all" || (p.acts ?? []).includes(actFilter))
    && (stageFilter==="all" || poseMatchesStage(p,stageFilter))
    && (mapType==="all"
      || (mapType==="reference" ? isReferenceOnlyPose(p)
        : Boolean(p.maps?.[mapType]?.trim())))
    && (!needle || [p.name,...(p.tags ?? []),...(p.aliases ?? []),...(p.triggers ?? []),
      p.category ?? "",...metadataPeople(p),...(p.acts ?? []),...(p.stages ?? []),
      ...(p.danbooru ?? []),p.promptHint ?? ""].join(" ").toLowerCase().includes(needle)));
  const start = Math.min(offset,Math.max(0,Math.ceil(poses.length/3)*3-12));
  const detail = allPoses.find(p=>p.id===detailId);
  const resetPage = () => setOffset(0);
  return <details className="scene-library" open={open} onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>Pose Library · {poses.length}</summary>
    {open && <>
      {stagePick && <div className="scene-stage-pick-banner" data-testid="scene-stage-pick">
        <span>Stage pose: {stagePick}</span>
        <button type="button" className="btn btn-quiet btn-sm" onClick={()=>{
          onStagePickDone?.();
        }}>Cancel</button>
      </div>}
      <div className="scene-library-tools">
        <input type="search" aria-label="Search poses" placeholder="Search poses" value={query}
          onChange={e=>{setQuery(e.target.value);resetPage();}}/>
        <label><input type="checkbox" checked={onlyStars} onChange={e=>{setOnlyStars(e.target.checked);resetPage();}}/> ★</label>
        <label><input type="checkbox" checked={extra} onChange={e=>setExtra(e.target.checked)}/> Extra pose</label>
        <select aria-label="Pose category" value={category} onChange={e=>{setCategory(e.target.value);resetPage();}}>
          <option value="all">All categories</option>
          {options.categories.map(value=><option key={value} value={value}>{value}</option>)}
        </select>
        <select aria-label="Pose person" value={peopleFilter} onChange={e=>{setPeopleFilter(e.target.value);resetPage();}}>
          <option value="all">All people</option>
          {options.people.map(value=><option key={value} value={value}>{value}</option>)}
        </select>
        <select aria-label="Pose act" value={actFilter} onChange={e=>{setActFilter(e.target.value);resetPage();}}>
          <option value="all">All acts</option>
          {options.acts.map(value=><option key={value} value={value}>{value}</option>)}
        </select>
        <select aria-label="Pose stage" value={stageFilter} onChange={e=>{setStageFilter(e.target.value);resetPage();}}>
          <option value="all">All stages</option>
          {STAGE_ORDER.map(value=><option key={value} value={value}>{value}</option>)}
        </select>
        <select aria-label="Pose map type" value={mapType} onChange={e=>{
          setMapType(e.target.value as "all"|"pose"|"depth"|"reference");resetPage();
        }}>
          <option value="all">Any map</option>
          <option value="pose">Pose map</option>
          <option value="depth">Depth map</option>
          <option value="reference">Reference only</option>
        </select>
        <a className="btn btn-quiet btn-sm" data-testid="scene-library-export"
          href={apiUrl(url+"/export")} download>Export ZIP</a>
        <input type="file" disabled={busy} accept=".png,.jpg,.jpeg,.webp,.json,.zip" onChange={e=>{
          const file=e.target.files?.[0]; e.target.value="";
          if(!file) return;
          setBatch(undefined);
          void run(async()=>{
            const body=new FormData(); body.append("file",file);
            setBatch(await apiFetch<Batch>(url+"/import/inspect",{method:"POST",body}));
          });
        }}/>
      </div>
      <label>Photo → DWPose
        <input type="file" disabled={busy || disabled} accept=".png,.jpg,.jpeg,.webp" onChange={e=>{
          const file=e.target.files?.[0]; e.target.value="";
          if(!file) return;
          void run(async()=>{
            const body=new FormData(); body.append("file",file);
            const {people}=await apiFetch<{people:Point[][]}>("scene-studio/photo-to-pose",{method:"POST",body});
            if(!people.length) throw new Error("No people detected");
            setQuery("");setOnlyStars(false);setCategory("all");setPeopleFilter("all");
            setActFilter("all");setStageFilter("all");setMapType("all");setOffset(0);
            setPerson({...person,photo:0});
            setPhoto({id:"photo",name:file.name,people});
          });
        }}/>
      </label>
      {batch && <div>{batch.poses.slice(0,5).map(p=>p.name).join(", ")} 
        <button disabled={busy} onClick={()=>void run(async()=>{
          await postJson(url+"/import",{token:batch.token}); setBatch(undefined); await library.refetch();
        })}>Import ({batch.poses.length})</button>
        <button onClick={()=>setBatch(undefined)}>Cancel</button></div>}
      {(error || library.isError) && <p role="alert">{error || String(library.error)}</p>}
      {detail && <div className="scene-pose-detail" data-testid="scene-pose-detail">
        <div className="scene-pose-detail-head">
          <strong>{detail.name}</strong>
          <button type="button" className="btn btn-quiet btn-sm" aria-label="Close pose details"
            onClick={()=>setDetailId("")}>×</button>
        </div>
        <dl>{detailValues(detail).map(([label,value])=>
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      </div>}
      <div className="scene-gallery" onScroll={e=>setOffset(Math.floor(e.currentTarget.scrollTop/132)*3)}>
        <div style={{height:Math.ceil(poses.length/3)*132}}>
          <div className="scene-gallery-grid" style={{transform:"translateY("+Math.floor(start/3)*132+"px)"}}>
            {poses.slice(start,start+12).map(original=>{
              const detected=detectedPeople(original);
              const index=person[original.id]??0;
              const points=detected[index];
              const result=points?lift(points):undefined;
              const p={...original,joints:result?.joints??original.actors?.[index]??original.joints};
              const count=detected.length||original.actors?.length||1;
              const note=result?"Approximate depth. Check: "+result.uncertain.join(", "):p.approximate?"Approximate rig":"";
              const referenceOnly=!p.joints && isReferenceOnlyPose(original);
              return <div key={p.id}>
              {count>1 && <select style={{position:"absolute",left:4,top:4,zIndex:1}} aria-label="Person" value={index}
                onChange={e=>setPerson({...person,[p.id]:Number(e.target.value)})}>
                {Array.from({length:count},(_,i)=><option key={i} value={i}>#{i+1}</option>)}
              </select>}
              <button title={p.name+" "+note+(referenceOnly?" Reference only":"")}
                disabled={disabled || busy || result?.usable===false || referenceOnly}
                onClick={()=>void run(async()=>{
                  await apply(p,extra,stagePick || undefined);
                  if(stagePick && !p.joints){onStagePickDone?.();setStageFilter("all");}
                })}>
                {p.preview ? <img loading="lazy" src={apiUrl("scene-studio/assets/"+p.preview)} alt=""/> :
                  <svg viewBox="-1.2 -2.2 2.4 2.5">{bones(p).map((b,i)=><line key={i} {...b} strokeWidth=".055"/>)}</svg>}
                {note?"⚠ ":""}{p.name}
                {referenceOnly && <span className="scene-pose-badge">Reference only</span>}
              </button>
              {p.id.length===64 && <button aria-label={"Favorite "+p.name} disabled={busy} onClick={()=>void run(async()=>{
                await apiFetch(url+"/items/"+p.id,{method:"PATCH",headers:{"Content-Type":"application/json"},
                  body:JSON.stringify({revision:library.data?.revision,favorite:!p.favorite})}); await library.refetch();
              })}>{p.favorite?"★":"☆"}</button>}
              <button type="button" className="scene-pose-info" aria-label={"Details "+p.name}
                onClick={()=>setDetailId(detailId===p.id?"":p.id)}>i</button>
            </div>;})}
          </div>
        </div>
      </div>
    </>}
  </details>;
}
