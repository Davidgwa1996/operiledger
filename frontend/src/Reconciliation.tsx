import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowDownLeft, ArrowUpRight, Landmark, Smartphone, Wallet } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api, errorMessage, money, scope, type Session } from "./api";
import { CommandForm, Amount, Reauth } from "./CommandForm";
import { Credit } from "./Credit";
import { Payables } from "./Suppliers";

type Account={id:string;name:string;method:string;balance?:string};
type Shift={id:string;actor_id:number;account_id:string;business_date:string;status:string;opening_cash:string;expected?:string;physical?:string;variance?:string};
type Receipt={id:string;reference:string;amount:string;remaining:string;observed_date:string;suggested_payment_ids:string[]};
type Payment={id:string;reference:string;method:string;remaining:string;self_reported:boolean;sale_id:string};
type Summary={expected:string;verified:string;observed:string;variance:string;reported:string;earlier_credit_repayments:string;deferred:string};
type ReconciliationData={accounts:Account[];shifts:Shift[];summary?:Summary;receipts?:Receipt[];payments?:Payment[];
  counts?:{id:string;reference:string;physical:string;expected:string;variance:string}[];transfers?:{id:string;source_id:string;destination_id:string;amount:string;reference:string}[]};
type Preview={id:string;confirmed:boolean;rows:{ordinal:number;reference:string;amount:string;fee:string;observed_date:string;status:string}[]};

function Accounts({accounts,label="Account",name="account_id"}:{accounts:Account[];label?:string;name?:string}) {
  return <label>{label}<select required name={name} defaultValue=""><option value="">Choose an account</option>{accounts.map(a=><option key={a.id} value={a.id}>{a.name} · {a.method.replace("_"," ")}</option>)}</select></label>;
}
const reference=<label>Reference<input required name="reference" maxLength={100}/></label>;
const url=(path:string)=>"reconciliation/"+path+"/";

type Allocation = {id:string;receipt__reference:string;payment_id:string;payment__sale_id:string|null;payment__repayment_id:string|null;
  amount:string;business_date:string;revision:number;reversal__business_date:string|null;reversal__reason:string|null};
function AllocationHistory({session,start,end,refresh}:{session:Session;start:string;end:string;refresh:()=>void}) {
  const [offset,setOffset]=useState(0);
  const query=useQuery({queryKey:["allocation-history",...scope(session),start,end,offset],
    queryFn:({signal})=>api<{matches:Allocation[];next_offset:number|null}>(url("matches")+"?"+new URLSearchParams({start,end,offset:String(offset),limit:"25"}),undefined,undefined,signal)});
  return <section className="panel"><h2>Receipt allocations</h2>{query.error && <p role="alert">{errorMessage(query.error)}</p>}
    {query.data?.matches.length===0 && <p>No allocations in this period.</p>}
    {query.data?.matches.map(row=><details key={row.id}><summary>{row.receipt__reference} · {money(row.amount,session.business.currency)} · {row.reversal__business_date?"Reversed":"Matched"}</summary>
      <p>{row.business_date} · {row.payment__sale_id?"Sale "+row.payment__sale_id:"Repayment "+row.payment__repayment_id}</p>
      {row.reversal__business_date ? <p>Reversed {row.reversal__business_date} · {row.reversal__reason}</p> : session.permissions.includes("corrections") &&
        <CommandForm endpoint={url("matches/reverse")} label="Reverse this allocation" build={f=>({reason:f.reason,match_id:row.id})} onSaved={()=>{void query.refetch();refresh();}}>
          <p>The full amount becomes available to match again. The receipt and original journal stay in the allocation history.</p>
          <label>Reason for reversing<input name="reason" required maxLength={240}/></label></CommandForm>}
    </details>)}<div className="paging"><button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-25))}>Previous</button>
      <button disabled={!query.data?.next_offset} onClick={()=>setOffset(query.data!.next_offset!)}>Next</button></div></section>;
}

function Statement({accounts,refresh,session}:{accounts:Account[];refresh:()=>void;session:Session}) {
  const [preview,setPreview]=useState<Preview>();
  const [offset,setOffset]=useState(0);
  const archive=useQuery({queryKey:["statement-imports",...scope(session),offset],queryFn:({signal})=>api<{imports:{id:string;account_id:string;created_at:string;confirmed:boolean}[];next_offset:number|null}>("reconciliation/statements/?limit=25&offset="+offset,undefined,undefined,signal)});
  return <section className="panel"><h2>Import statement</h2><p>Select a UTF-8 CSV and enter its column headers. The server previews each row before confirmation.</p>
    <CommandForm<Preview> label="Preview statement" endpoint={url("statements/preview")} onSaved={p=>{setPreview(p);void archive.refetch();}} build={async(f,form)=>{
      const file=form.get("statement");if(!(file instanceof File) || !file.size || file.size>131072)throw Error("Choose a CSV up to 128 KiB.");
      return {account_id:f.account_id,csv:await file.text(),mapping:{date:f.date,reference:f.reference,amount:f.amount,...(f.fee ? {fee:f.fee}:{}),...(f.currency ? {currency:f.currency}:{})}};
    }}>
      <Accounts accounts={accounts}/><label>Statement CSV<input type="file" accept=".csv,text/csv" required name="statement"/></label>
      {["date","reference","amount","fee","currency"].map(k=><label key={k}>{k.charAt(0).toUpperCase()+k.slice(1)} column{["fee","currency"].includes(k) ? " (optional)":""}<input name={k} required={!["fee","currency"].includes(k)} defaultValue={["fee","currency"].includes(k) ? "":k}/></label>)}
    </CommandForm>
    {preview && <div><h3>Statement preview</h3><div className="table-scroll"><table><thead><tr><th>Row</th><th>Date</th><th>Reference</th><th>Amount</th><th>Fee</th><th>Status</th></tr></thead><tbody>
      {preview.rows.map(r=><tr key={r.ordinal}><td>{r.ordinal}</td><td>{r.observed_date}</td><td>{r.reference}</td><td>{r.amount}</td><td>{r.fee}</td><td>{r.status.replaceAll("_"," ")}</td></tr>)}</tbody></table></div>
      {preview.confirmed ? <p>Statement previously confirmed.</p> : <CommandForm label="Confirm statement" endpoint={url("statements/confirm")} disabled={preview.rows.some(r=>r.status==="conflict")} build={()=>({import_id:preview.id})} onSaved={()=>{setPreview({...preview,confirmed:true});refresh();void archive.refetch();}}/>}</div>}
      <h3>Import history</h3>{archive.error && <p role="alert">{errorMessage(archive.error)}</p>}<ul className="record-list">{archive.data?.imports.map(i=><li key={i.id}><div><strong>{accounts.find(a=>a.id===i.account_id)?.name ?? i.account_id}</strong><small>{i.created_at.slice(0,10)} · {i.confirmed ? "Confirmed":"Previewed"}</small></div>{session.permissions.includes("exports") && <a href={"/api/v1/reconciliation/statements/"+i.id+"/original/"}>Download original</a>}</li>)}</ul>
      <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button className="secondary" disabled={!archive.data?.next_offset} onClick={()=>setOffset(archive.data!.next_offset!)}>Next</button></div></section>;
}

export function Reconciliation({session,day}:{session:Session;day:string}) {
  const manager=session.permissions.includes("reconcile");
  const [params,setParams]=useSearchParams();
  const requested=params.get("tab");
  const tab=requested==="debtors" && session.permissions.includes("credit") ? "Credit" :
    requested==="creditors" && manager ? "Payables" :
    manager && ["Collections","Allocations","Accounts","Statements","Shifts"].includes(requested ?? "") ? requested! :
    manager ? "Collections" : "Shifts";
  const setTab=(next:string)=>{const updated=new URLSearchParams(params);updated.set("tab",next==="Credit"?"debtors":next==="Payables"?"creditors":next);setParams(updated);};
  const [dates,setDates]=useState({start:params.get("start") || day,end:params.get("end") || day});
  const data=useQuery({queryKey:["reconciliation",...scope(session),dates.start,dates.end],queryFn:({signal})=>api<ReconciliationData>("reconciliation/?start="+dates.start+"&end="+dates.end,undefined,undefined,signal),refetchInterval:5000,retry:1});
  const refresh=()=>{void data.refetch();};
  if(data.isError)return <section className="panel"><p role="alert">{errorMessage(data.error)}</p>
    <button type="button" onClick={()=>{setDates({start:day,end:day});void data.refetch();}}>Return to today's collections</button></section>;
  if(!data.data)return <p role="status">Loading money accounts…</p>;
  const {accounts,shifts,receipts=[],payments=[],summary}=data.data;
  const format=(value:string)=>money(value,session.business.currency);
  const accountName=(id:string)=>accounts.find(a=>a.id===id)?.name ?? id;
  const cash=accounts.filter(a=>a.method==="cash");
  const tabs=manager ? ["Collections","Allocations","Accounts","Statements","Payables","Shifts"]:["Shifts"];
  if(session.permissions.includes("credit")) tabs.push("Credit");
  return <>{manager && <section className="panel ol-money-hub"><div><span className="ol-eyebrow">MONEY MANAGEMENT</span><h2>Money, debtors and creditors</h2><p>Record verified payments and transfers between your own accounts. OperiLedger does not yet initiate live bank or M-PESA payments.</p></div><div className="ol-money-grid"><button type="button" className="secondary" onClick={()=>setTab("Collections")}><ArrowDownLeft/> Record money received</button><button type="button" className="secondary" onClick={()=>setTab("Accounts")}><Landmark/> Add or manage accounts</button><button type="button" className="secondary" onClick={()=>setTab("Payables")}><ArrowUpRight/> Record supplier payment</button>{session.permissions.includes("claims") && <Link to="/expenses" className="ol-money-link"><Wallet/> Record money spent</Link>}</div><p className="ol-help"><Smartphone size={16}/> For actual transfers, use your bank or M-PESA first, then record the confirmed payment here. Direct payment integration requires provider approval.</p></section>}{manager && tab!=="Credit" && <Reauth/>}<div className="actions ol-section-tabs">{tabs.map(t=><button key={t} aria-pressed={t===tab} className={t===tab ? "":"secondary"} onClick={()=>setTab(t)}>{t==="Credit"?"Debtors":t==="Payables"?"Creditors":t}</button>)}</div>
  {tab==="Credit" && <Credit session={session}/>}
  {tab==="Allocations" && manager && <AllocationHistory key={dates.start+dates.end} session={session} start={dates.start} end={dates.end} refresh={refresh}/>}
  {tab==="Payables" && manager && <Payables session={session} day={day} accounts={accounts}/>}
  {tab==="Collections" && manager && <><section className="panel"><h2>Collections</h2><form className="range-form" onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);setDates({start:String(d.get("start")),end:String(d.get("end"))});}}>
    <label>From<input type="date" name="start" defaultValue={dates.start} required/></label><label>Through<input type="date" name="end" defaultValue={dates.end} required/></label><button className="secondary">Apply dates</button></form>
    {summary && <dl className="figures">{([["Reported","reported"],["Deferred settlement","deferred"],["Earlier credit repayments","earlier_credit_repayments"],["Expected","expected"],["Independently observed","observed"],["Matched receipts","verified"],["Matched minus expected","variance"]] as const).map(([l,k])=>summary[k]!==undefined && <div key={k}><dt>{l}</dt><dd>{format(summary[k])}</dd></div>)}</dl>}</section>
    <div className="dual"><section className="panel"><h2>Record independent receipt</h2><CommandForm label="Record verified receipt" endpoint={url("receipts")} onSaved={refresh}>
      <Accounts accounts={accounts}/>{reference}<Amount label="Gross amount"/><Amount name="fee" label="Settlement fee" value="0"/><label>Observed date<input required type="date" name="observed_date" max={day} defaultValue={day}/></label></CommandForm></section>
    <section className="panel"><h2>Match a receipt</h2><CommandForm label="Confirm allocation" endpoint={url("matches")} onSaved={refresh}>
      <label>Independent receipt<select name="receipt_id" required defaultValue=""><option value="">Choose a receipt</option>{receipts.filter(r=>Number(r.remaining)>0).map(r=><option key={r.id} value={r.id}>{r.reference} · {format(r.remaining)}</option>)}</select></label>
      <label>Reported payment<select name="payment_id" required defaultValue=""><option value="">Choose a payment</option>{payments.filter(p=>!p.self_reported).map(p=><option key={p.id} value={p.id}>{p.reference || p.sale_id} · {p.method} · {format(p.remaining)}</option>)}</select></label><Amount label="Amount to match"/></CommandForm></section></div>
    <section className="panel"><h2>Independent receipts</h2><ul className="record-list">{receipts.map(r=><li key={r.id}><div><strong>{r.reference}</strong><small>{r.observed_date} · {r.suggested_payment_ids.length > 1 ? "Multiple possible matches" : r.suggested_payment_ids.length===1 ? "Possible match" : "No suggested match"}</small></div><span>{format(r.remaining)} unmatched</span></li>)}</ul>{!receipts.length && <p className="empty">No receipts in the selected period.</p>}</section>
    <section className="panel narrow"><h2>Document a settlement delay</h2><CommandForm label="Record timing difference" endpoint={url("timing")} onSaved={refresh}><label>Reported payment<select name="payment_id" required defaultValue=""><option value="">Choose a noncash payment</option>{payments.filter(p=>p.method!=="cash").map(p=><option key={p.id} value={p.id}>{p.reference} · {format(p.remaining)}</option>)}</select></label><label>Expected settlement date<input type="date" required name="due_date"/></label><label>Reason<textarea required name="reason"/></label></CommandForm></section></>}
  {tab==="Accounts" && manager && <><section className="panel"><h2>Money accounts</h2><p>These are bookkeeping balances, not live bank balances.</p><ul className="record-list">{accounts.map(a=><li key={a.id}><div><strong>{a.name}</strong><small>{a.method.replace("_"," ")}</small></div><span>{a.balance!==undefined ? format(a.balance):"—"}</span></li>)}</ul></section>
    <div className="dual"><section className="panel"><h2>Open an account</h2><p>Add a cash till, bank account or M-PESA account you already use. Use a recognisable name, not a PIN or password.</p><CommandForm label="Create account" endpoint={url("accounts")} onSaved={refresh}><label>Account name<input required name="name" maxLength={100} list="ol-money-names" placeholder="e.g. KCB ending 1234"/></label><datalist id="ol-money-names">{["Cash till","M-PESA business","KCB bank","Equity Bank","Co-operative Bank","Absa Bank","Standard Chartered","Other bank"].map(n=><option key={n} value={n}/>)}</datalist>
      <label>Method<select name="method">{["cash","bank","mobile_money","card"].map(m=><option value={m} key={m}>{m==="mobile_money"?"Mobile money / M-PESA":m==="bank"?"Bank account":m==="cash"?"Cash": "Card settlement"}</option>)}</select></label><Amount name="opening_balance" label="Opening balance" value="0"/></CommandForm></section>
    <section className="panel"><h2>Internal transfer</h2><p>Record money already moved between your business accounts. This does not send real money.</p><CommandForm label="Record completed transfer" endpoint={url("transfers")} onSaved={refresh}><Accounts accounts={accounts} name="source_id" label="From account"/><Accounts accounts={accounts} name="destination_id" label="To account"/><Amount/>{reference}</CommandForm></section></div>
    <section className="panel"><h2>Cash count</h2><CommandForm label="Record physical count" endpoint={url("counts")} onSaved={refresh}><Accounts accounts={cash}/><Amount name="physical_amount" label="Physical cash"/>{reference}</CommandForm>
      <ul className="record-list">{data.data.counts?.map(c=><li key={c.id}><div><strong>{c.reference}</strong><small>Physical {format(c.physical)} · Expected {format(c.expected)}</small></div><span>Variance {format(c.variance)}</span></li>)}</ul></section>
    <section className="panel"><h2>Recent transfers</h2><ul className="record-list">{data.data.transfers?.map(t=><li key={t.id}><div><strong>{t.reference}</strong><small>{accountName(t.source_id)} → {accountName(t.destination_id)}</small></div><span>{format(t.amount)}</span></li>)}</ul></section></>}
  {tab==="Statements" && manager && <Statement accounts={accounts} refresh={refresh} session={session}/>}
  {tab==="Shifts" && <><section className="panel narrow"><h2>Open cashier shift</h2><CommandForm label="Open shift" endpoint={url("shifts/open")} onSaved={refresh}><Accounts accounts={cash}/><Amount name="opening_cash" label="Opening cash"/></CommandForm></section>
    <section className="panel"><h2>Cashier shifts</h2>{shifts.map(s=><details key={s.id}><summary>{accountName(s.account_id)} · {s.business_date} · {s.status.replace("_"," ")}</summary>
      <p>Opening cash {format(s.opening_cash)}</p>{s.variance!==undefined && <p>Expected {format(s.expected!)} · Physical {format(s.physical!)} · Variance {format(s.variance)}</p>}
      {s.status==="open" && <CommandForm label="Close shift" endpoint={url("shifts/close")} build={f=>({...f,shift_id:s.id})} onSaved={refresh}><Amount name="physical_cash" label="Closing physical cash"/></CommandForm>}
      {s.status==="closed" && manager && s.actor_id!==session.membership_id && <CommandForm label="Sign off shift" endpoint={url("shifts/signoff")} build={f=>({...f,shift_id:s.id})} onSaved={refresh}><label>Review note<input required name="note" maxLength={240}/></label></CommandForm>}</details>)}
      {!shifts.length && <p className="empty">No shifts in this view.</p>}</section></>}</>;
}
