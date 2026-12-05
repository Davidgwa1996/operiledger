import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { api, errorMessage, scope, type Session } from "./api";
import { CommandForm } from "./CommandForm";

type CaseRow={id:string;source_type:string;source_id:string;question:string;assignee_id:number;priority:string;status:string;due_date:string|null;created_at:string};
type CaseDetail=CaseRow & {messages:{id:string;text:string;author:string;created_at:string;kind:string}[];evidence:{id:string;created_at:string}[]};
type Notice={id:string;title:string;category:string;severity:string;read:boolean;target:string;created_at:string};

export function EvidenceUpload({kind,id,onSaved}:{kind:"investigation_id"|"claim_id"|"expense_id"|"receipt_id";id:string;onSaved:()=>void}) {
  return <CommandForm label="Attach evidence" endpoint="evidence/" build={(_,form)=>{const file=form.get("file");if(!(file instanceof File) || !file.size || file.size>2097152)throw Error("Choose a JPEG or PNG of up to 2 MiB.");const data=new FormData();data.set("file",file);data.set(kind,id);return data;}} onSaved={onSaved}>
    <label>Evidence image (JPEG or PNG, up to 2 MiB)<input required type="file" accept="image/jpeg,image/png" name="file"/></label>
  </CommandForm>;
}

function CaseView({id,session}:{id:string;session:Session}) {
  const response=useQuery({queryKey:["case",...scope(session),id],queryFn:({signal})=>api<CaseDetail>("investigations/"+id+"/",undefined,undefined,signal),refetchInterval:5000});
  if(response.isError)return <p className="notice" role="alert">{errorMessage(response.error)}</p>;
  if(!response.data)return <p>Loading case…</p>;
  const c=response.data,url="investigations/"+id+"/", refresh=()=>{void response.refetch();};
  return <section className="panel"><h2>{c.question}</h2><p>{c.status.replaceAll("_"," ")} · {c.priority} priority</p><small>Case {c.id}</small>
    <ul className="record-list">{c.messages.map(m=><li key={m.id}><div><strong>{m.author}</strong><p>{m.text}</p><small>{new Date(m.created_at).toLocaleString(undefined,{timeZone:session.business.timezone})}</small></div></li>)}</ul>
    <h3>Evidence</h3><ul>{c.evidence.map(e=><li key={e.id}><a href={"/api/v1/evidence/"+e.id+"/"} target="_blank" rel="noreferrer">View evidence · {e.created_at.slice(0,10)}</a></li>)}</ul>
    {!["closed","resolved"].includes(c.status) && <><CommandForm label="Send reply" endpoint={url+"messages/"} onSaved={refresh}><label>Reply<textarea name="text" required maxLength={2000}/></label></CommandForm><EvidenceUpload kind="investigation_id" id={id} onSaved={refresh}/></>}
    {session.permissions.includes("investigations") && <details><summary>Update case status</summary><CommandForm label="Update status" endpoint={url+"status/"} onSaved={refresh}><label>New status<select name="status" defaultValue=""><option value="" disabled>Choose a status</option>{["awaiting_response","under_review","resolved","closed","reopened"].filter(s=>s!==c.status).map(s=><option key={s} value={s}>{s.replaceAll("_"," ")}</option>)}</select></label><label>Reason or resolution<textarea name="reason" required maxLength={2000}/></label></CommandForm></details>}</section>;
}

function Notifications({session,openCase}:{session:Session;openCase:(id:string)=>void}) {
  const [offset,setOffset]=useState(0),[error,setError]=useState("");
  const notices=useQuery({queryKey:["notifications",...scope(session),offset],queryFn:({signal})=>api<{notifications:Notice[];unread_count:number;next_offset:number|null}>("notifications/?limit=25&offset="+offset,undefined,undefined,signal),refetchInterval:5000});
  const prefs=useQuery({queryKey:["notice-preferences",...scope(session)],queryFn:({signal})=>api<{muted_categories:string[];categories:string[]}>("notifications/preferences/",undefined,undefined,signal)});
  async function mark(id:string,read:boolean) {
    try {setError("");await api("notifications/"+id+"/read/",{read},crypto.randomUUID());await notices.refetch();}
    catch(e){setError(errorMessage(e));}
  }
  return <section className="panel"><h2>Notifications{notices.data ? " · "+notices.data.unread_count+" unread":""}</h2>{(error || notices.error) && <p className="notice" role="alert">{error || errorMessage(notices.error)}</p>}
    <ul className="record-list">{notices.data?.notifications.map(n=>{
      const target=typeof n.target==="string" ? n.target.match(/(?:investigation[s]?\/|investigations\?case=)([\da-f-]{36})/i)?.[1]:undefined;
      const safeRoutes=["/","/sales","/inventory","/expenses","/investigations","/reconciliation",...(session.permissions.includes("reports") ? ["/reports?register=receivable-ageing","/reports?register=supplier-ageing"]:[]),...(session.permissions.includes("employees") ? ["/team"]:[]),...(session.permissions.includes("settings") ? ["/settings"]:[])];
      return <li key={n.id}><div><strong>{n.title}</strong><small>{n.read ? "Read":"Unread"} · {n.category} · {n.severity}</small>{target ? <button className="text-button" onClick={()=>openCase(target)}>View case</button> : safeRoutes.includes(n.target) && <Link className="inline-link" to={n.target}>Open workspace</Link>}</div>
        <button className="secondary" onClick={()=>void mark(n.id,!n.read)}>{n.read ? "Mark unread":"Mark read"}</button></li>;})}</ul>
    {notices.data && !notices.data.notifications.length && <p className="empty">No notifications yet.</p>}
    <div className="paging"><button disabled={!offset} className="secondary" onClick={()=>setOffset(offset-25)}>Previous</button><button disabled={!notices.data?.next_offset} className="secondary" onClick={()=>setOffset(notices.data!.next_offset!)}>Next</button></div>
    {prefs.data && <details><summary>Notification preferences</summary><p>Muted categories arrive as read.</p><CommandForm key={prefs.data.muted_categories.join(",")} noKey endpoint="notifications/preferences/" label="Save preferences" build={(_,form)=>({muted_categories:form.getAll("muted")})} onSaved={()=>void prefs.refetch()}>
      {prefs.data.categories.map(c=><label className="checkbox" key={c}><input name="muted" value={c} type="checkbox" defaultChecked={prefs.data!.muted_categories.includes(c)}/>{c}</label>)}</CommandForm></details>}</section>;
}

export function Investigations({session,day}:{session:Session;day:string}) {
  const [params,setParams]=useSearchParams(), [offset,setOffset]=useState(0);
  const selected=params.get("case") ?? "", selectedTab=params.get("tab") ?? "cases";
  const manager=session.permissions.includes("investigations");
  const cases=useQuery({queryKey:["cases",...scope(session),offset],queryFn:({signal})=>api<{investigations:CaseRow[];next_offset:number|null}>("investigations/?limit=25&offset="+offset,undefined,undefined,signal),enabled:selectedTab==="cases",refetchInterval:5000});
  const members=useQuery({queryKey:["investigation-assignees",...scope(session)],queryFn:({signal})=>api<{members:{id:number;name:string}[]}>("investigations/assignees/",undefined,undefined,signal),enabled:manager && selectedTab==="new"});
  const openCase=(id:string)=>setParams({case:id});
  return <><div className="actions">{[["cases","Investigations"],["notifications","Notifications"],...(manager ? [["new","Open investigation"]]:[])].map(([id,title])=><button key={id} className={selectedTab===id ? "":"secondary"} aria-pressed={selectedTab===id} onClick={()=>setParams({tab:id})}>{title}</button>)}</div>
    {selectedTab==="notifications" ? <Notifications session={session} openCase={openCase}/> : selectedTab==="new" && manager ? <section className="panel narrow"><h2>Open an investigation</h2><CommandForm label="Open case" endpoint="investigations/" build={f=>({source_type:f.source_type,source_id:f.source_id.trim(),assignee_id:Number(f.assignee_id),priority:f.priority,question:f.question,...(f.due_date ? {due_date:f.due_date}:{})})} onSaved={r=>{openCase(r.id);void cases.refetch();}}>
      <label>Record type<select name="source_type" defaultValue={params.get("type") ?? "sale"}><option value="sale">Sale</option><option value="expense">Expense</option><option value="payment">Payment</option></select></label>
      <label>Record reference<input name="source_id" required defaultValue={params.get("source") ?? ""}/></label><label>Assign to<select required name="assignee_id" defaultValue=""><option value="">Choose a member</option>{members.data?.members.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
      {members.isError && <p role="alert">{errorMessage(members.error)}</p>}<label>Question<textarea name="question" required maxLength={2000}/></label><label>Priority<select name="priority"><option>normal</option><option>high</option><option>urgent</option></select></label>
      <label>Due date (optional)<input type="date" min={day} name="due_date"/></label></CommandForm></section> : selected ? <><button className="text-button" onClick={()=>setParams({tab:"cases"})}>Back to investigations</button><CaseView key={selected} id={selected} session={session}/></> :
      <section className="panel"><h2>{manager ? "Business investigations":"Assigned investigations"}</h2>{cases.isError && <p className="notice" role="alert">{errorMessage(cases.error)}</p>}
      <ul className="record-list">{cases.data?.investigations.map(c=><li key={c.id}><div><strong>{c.question}</strong><small>{c.source_type} · {c.priority} · {c.status.replaceAll("_"," ")}</small></div><button className="secondary" onClick={()=>openCase(c.id)}>Open case</button></li>)}</ul>
      {cases.data && !cases.data.investigations.length && <p className="empty">No investigations in this view.</p>}
      <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button className="secondary" disabled={!cases.data?.next_offset} onClick={()=>setOffset(cases.data!.next_offset!)}>Next</button></div></section>}</>;
}
