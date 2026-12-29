import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch, apiUrl, postJson } from "../../api/client";
import { builtin, bones, roles, templates, type QuickPose } from "./poseQuick";
import type { StudioSceneMetaV2 } from "./sceneMeta";

const url = "scene-studio/pose-libs";
interface Library { poses: QuickPose[]; revision: number }
type Batch = Library & {token:string};

export function PoseLibraryPanel({apply,disabled}:{
  apply:(pose:QuickPose,extra:boolean)=>Promise<void>; disabled:boolean;
}) {
  const [open,setOpen] = useState(false);
  const [query,setQuery] = useState("");
  const [onlyStars,setOnlyStars] = useState(false);
  const [batch,setBatch] = useState<Batch>();
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [extra,setExtra] = useState(false);
  const [offset,setOffset] = useState(0);
  const library = useQuery({queryKey:["pose-library"],queryFn:()=>apiFetch<Library>(url),enabled:open});
  const run = async (fn:()=>Promise<void>) => {
    setBusy(true); setError("");
    try { await fn(); } catch(e) { setError(String(e)); } finally { setBusy(false); }
  };
  const poses = [...builtin,...(library.data?.poses ?? [])].filter(p =>
    !p.hidden && (!onlyStars || p.favorite) && [p.name,...(p.tags ?? [])].join(" ").toLowerCase().includes(query.toLowerCase()));
  const start = Math.min(offset,Math.max(0,Math.ceil(poses.length/3)*3-12));
  return <details className="scene-library" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>Pose Library · {poses.length}</summary>
    {open && <>
      <div className="scene-library-tools">
        <input type="search" aria-label="Search poses" placeholder="Search poses" value={query} onChange={e=>setQuery(e.target.value)}/>
        <label><input type="checkbox" checked={onlyStars} onChange={e=>setOnlyStars(e.target.checked)}/> ★</label>
        <label><input type="checkbox" checked={extra} onChange={e=>setExtra(e.target.checked)}/> Extra pose</label>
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
      {batch && <div>{batch.poses.slice(0,5).map(p=>p.name).join(", ")} 
        <button disabled={busy} onClick={()=>void run(async()=>{
          await postJson(url+"/import",{token:batch.token}); setBatch(undefined); await library.refetch();
        })}>Import ({batch.poses.length})</button>
        <button onClick={()=>setBatch(undefined)}>Cancel</button></div>}
      {(error || library.isError) && <p role="alert">{error || String(library.error)}</p>}
      <div className="scene-gallery" onScroll={e=>setOffset(Math.floor(e.currentTarget.scrollTop/132)*3)}>
        <div style={{height:Math.ceil(poses.length/3)*132}}>
          <div className="scene-gallery-grid" style={{transform:"translateY("+Math.floor(start/3)*132+"px)"}}>
            {poses.slice(start,start+12).map(p=><div key={p.id}>
              <button title={p.name} disabled={disabled || busy} onClick={()=>void run(()=>apply(p,extra))}>
                {p.preview ? <img loading="lazy" src={apiUrl("scene-studio/assets/"+p.preview)} alt=""/> :
                  <svg viewBox="-1.2 -2.2 2.4 2.5">{bones(p).map((b,i)=><line key={i} {...b} strokeWidth=".055"/>)}</svg>}
                {p.name}
              </button>
              {p.id.length===64 && <button aria-label={"Favorite "+p.name} disabled={busy} onClick={()=>void run(async()=>{
                await apiFetch(url+"/items/"+p.id,{method:"PATCH",headers:{"Content-Type":"application/json"},
                  body:JSON.stringify({revision:library.data?.revision,favorite:!p.favorite})}); await library.refetch();
              })}>{p.favorite?"★":"☆"}</button>}
            </div>)}
          </div>
        </div>
      </div>
    </>}
  </details>;
}

export function ReferenceRoles({meta,change,subjects,names}:{
  meta:StudioSceneMetaV2; change:(value:StudioSceneMetaV2)=>void; subjects:string[]; names:string[];
}) {
  return <>{meta.references.map((b,i)=>{
    const update=(patch:Partial<typeof b>)=>change({...meta,references:meta.references.map(r=>r.id===b.id?{...r,...patch}:r)});
    return <details className="scene-library" key={b.id}>
      <summary>{names[i]} · {b.subject} {b.roles?.join(", ")}</summary>
      <div className="scene-library-tools">
        <select aria-label="Subject" value={b.subject ?? ""} onChange={e=>update({subject:e.target.value || undefined})}>
          <option value="">—</option>{[...subjects,"Extra","Location","Object"].map(s=><option key={s}>{s}</option>)}
        </select>
        <select aria-label="Reference template" value="" onChange={e=>update({roles:e.target.value.split(",")})}>
          <option disabled value="">Template</option>{templates.map(t=><option key={t.join()} value={t.join()}>{t.join(" + ")}</option>)}
        </select>
        {roles.map(role=><label key={role}><input type="checkbox" checked={b.roles?.includes(role) ?? false}
          onChange={e=>update({roles:e.target.checked?[...(b.roles??[]),role]:b.roles?.filter(r=>r!==role)})}/>{role}</label>)}
      </div>
    </details>;
  })}</>;
}
