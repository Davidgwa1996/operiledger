import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, decimalText, errorMessage, money, scope, type Product, type Sale, type Session } from "./api";
import { Amount, CommandForm, Reauth } from "./CommandForm";
import { SaleForm, type Pending } from "./SaleForm";

type Returned={id:string;sale_id:string;product_id:string;quantity:string;amount:string;credit_offset:string;cost:string;disposition:string;reason:string;outstanding:string};
type Correction={id:string;sale_id:string;product_id:string;original_quantity:string;corrected_quantity:string;quantity_restored:string;revenue_reduction:string;cost_restored:string;reason:string};
type Refund={id:string;return_id:string;account_id:string;amount:string;reference:string};
type SaleVoid={id:string;sale_id:string;replacement_id:string|null;kind:string;reason:string;business_date:string};
type TenderChange={id:string;payment_id:string;method:string;reference:string;reason:string;business_date:string};

export function ReplacementForm({sale,session,products,online,onSaved}:{
  sale:Sale;session:Session;products:Product[];online:boolean;onSaved:()=>Promise<void>
}) {
  const [opened,setOpened]=useState(false),[pending,setPending]=useState<Pending>();
  return <details onToggle={event=>{if(event.currentTarget.open)setOpened(true);}}><summary>Replace a wrong-product sale</summary>
    {opened && <><p>Enter the items actually delivered and the payments received. The original receipt and its replacement remain linked.</p><Reauth/>
      <SaleForm session={session} products={products} pending={pending} onPending={setPending} onRefresh={onSaved}
        online={online} replaceSaleId={sale.id}/></>}
  </details>;
}
export function ReturnForm({sale,onSaved}:{sale:Sale;onSaved:()=>void}) {
  return <details><summary>Record a customer return</summary><p>Inspect the returned item and record its condition. {Number(sale.credit_at_sale ?? 0)>0 && "The return reduces the unpaid credit balance first. "}Any refund is paid separately from verified funds.</p><Reauth/>
    <CommandForm endpoint="returns/" label="Record return" build={f=>({...f,sale_id:sale.id})} onSaved={onSaved}>
      <label>Sale line<select name="product_id" required defaultValue=""><option value="">Choose an item</option>{sale.items.map(i=><option key={i.product_id} value={i.product_id}>{i.name} · Original {decimalText(i.quantity)} {i.unit}</option>)}</select></label>
      <label>Returned quantity<input name="quantity" required inputMode="decimal"/></label>
      <label>Disposition<select name="disposition" required defaultValue=""><option value="">Inspect and select</option><option value="sellable">Sellable stock</option><option value="damaged">Damaged stock</option><option value="service">Service credit</option></select></label>
      <label>Return reason<textarea name="reason" required maxLength={240}/></label></CommandForm></details>;
}

const historyTabs=[
  {id:"returns",label:"Returns",endpoint:"returns",field:"returns"},
  {id:"refunds",label:"Refunds",endpoint:"refunds",field:"refunds"},
  {id:"corrections",label:"Corrections",endpoint:"corrections",field:"corrections"},
  {id:"voids",label:"Sale voids",endpoint:"sale-voids",field:"voids"},
  {id:"changes",label:"Tender changes",endpoint:"tender-changes",field:"changes"},
] as const;
type HistoryTab=(typeof historyTabs)[number]["id"];

export function ReturnHistory({session}:{session:Session}) {
  const [offset,setOffset]=useState(0),[tab,setTab]=useState<HistoryTab>("returns");
  const current=historyTabs.find(t=>t.id===tab)!;
  const rows=useQuery({queryKey:["return-history",...scope(session),tab,offset],queryFn:({signal})=>api<{returns?:Returned[];refunds?:Refund[];corrections?:Correction[];voids?:SaleVoid[];changes?:TenderChange[];next_offset:number|null}>(current.endpoint+"/?limit=25&offset="+offset,undefined,undefined,signal)});
  const treasury=session.permissions.includes("reconcile");
  const accounts=useQuery({queryKey:["return-accounts",...scope(session)],queryFn:({signal})=>api<{accounts:{id:string;name:string}[]}>("reconciliation/",undefined,undefined,signal),enabled:tab==="returns" && treasury});
  const format=(v:string)=>money(v,session.business.currency);
  return <section className="panel"><h2>Sale adjustments</h2><div className="actions">{historyTabs.map(t=><button key={t.id} className={tab===t.id ? "":"secondary"} onClick={()=>{setOffset(0);setTab(t.id);}}>{t.label}</button>)}</div>
    {rows.isError && <p className="notice" role="alert">{errorMessage(rows.error)}</p>}
    {rows.data?.returns?.map(r=><details key={r.id}><summary>{format(r.amount)} · {r.disposition} · {r.id}</summary><p>{r.reason}</p><p>Original sale {r.sale_id} · Quantity {decimalText(r.quantity)} · Credit balance reduced {format(r.credit_offset)} · Outstanding refund {format(r.outstanding)}</p>
      {treasury && Number(r.outstanding)>0 && <><Reauth/><CommandForm endpoint="refunds/" label="Pay refund" build={f=>({...f,return_id:r.id})} onSaved={()=>void rows.refetch()}>
        <label>Payment account<select name="account_id" required defaultValue=""><option value="">Choose an account</option>{accounts.data?.accounts.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <Amount label="Refund amount" value={r.outstanding}/><label>Payment reference<input name="reference" required maxLength={100}/></label></CommandForm></>}</details>)}
    {rows.data?.refunds?.map(r=><details key={r.id}><summary>{r.reference} · {format(r.amount)}</summary><p>Original return {r.return_id} · Account {r.account_id}</p></details>)}
    {rows.data?.corrections?.map(c=><details key={c.id}><summary>{c.sale_id} · {c.reason}</summary><p>Quantity {decimalText(c.original_quantity)} → {decimalText(c.corrected_quantity)}</p><p>Revenue reduced {format(c.revenue_reduction)} · Cost restored {format(c.cost_restored)}</p></details>)}
    {rows.data?.voids?.map(v=><details key={v.id}><summary>{v.kind.replace("_"," ")} · {v.sale_id}</summary><p>{v.reason}</p><p>Date {v.business_date}{v.replacement_id ? " · Replacement " + v.replacement_id : ""}</p></details>)}
    {rows.data?.changes?.map(c=><details key={c.id}><summary>{c.method.replace("_"," ")} · {c.payment_id}</summary><p>{c.reason}</p><p>Date {c.business_date}{c.reference ? " · Ref " + c.reference : ""}</p></details>)}
    {rows.data && !rows.data[current.field]?.length && <p className="empty">No {current.label.toLowerCase()} on this page.</p>}
    <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button className="secondary" disabled={!rows.data?.next_offset} onClick={()=>setOffset(rows.data!.next_offset!)}>Next</button></div>
  </section>;
}
