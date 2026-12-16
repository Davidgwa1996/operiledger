import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, errorMessage, money, scope, type Session } from "./api";
import { Amount, CommandForm } from "./CommandForm";

type Supplier={id:string;name:string};
type Invoice={id:string;supplier:string;reference:string;source_id:string;source:string;due_date:string;principal:string;outstanding:string;days_overdue:number};
type Totals={invoices:Invoice[];next_offset:number|null;business_payables:string;assigned_to_suppliers:string;unassigned_payables:string};
type Payment={id:string;invoice_id:string;reference:string;amount:string;date:string};
type VendorReturn={id:string;supplier:string;invoice:string;reference:string;quantity:string;reason:string;credit:string;payable_offset:string;refund_due:string};

function VendorReturns({session,invoices,accounts,onChange}:{session:Session;invoices:Invoice[];accounts:{id:string;name:string}[];onChange:()=>void}) {
  const [offset,setOffset]=useState(0);
  const query=useQuery({queryKey:["supplier-returns",...scope(session),offset],queryFn:({signal})=>
    api<{returns:VendorReturn[];next_offset:number|null}>("reconciliation/supplier-returns/?limit=25&offset="+offset,undefined,undefined,signal)});
  const refresh=()=>{void query.refetch();onChange();};
  const format=(v:string)=>money(v,session.business.currency);
  return <section className="panel"><h2>Returns to suppliers</h2>
    {session.permissions.includes("inventory") && <details><summary>Return purchased stock</summary>
      <CommandForm endpoint="reconciliation/supplier-returns/" label="Post supplier return" onSaved={refresh}>
        <label>Purchase invoice<select name="invoice_id" required defaultValue=""><option value="">Choose an invoice</option>
          {invoices.filter(i=>i.source==="purchase").map(i=><option key={i.id} value={i.id}>{i.supplier} · {i.reference}</option>)}</select></label>
        <label>Quantity returned in base units<input name="quantity" required inputMode="decimal"/></label><Amount name="credit" label="Agreed credit note amount"/>
        <label>Supplier credit note reference<input name="reference" required maxLength={100}/></label>
        <label>Reason for returning stock<input name="reason" required maxLength={240}/></label>
      </CommandForm></details>}
    {query.error && <p role="alert">{errorMessage(query.error)}</p>}
    {query.data?.returns.map(r=><details key={r.id}><summary>{r.supplier} · {r.reference} · {format(r.credit)}</summary>
      <p>{r.quantity} units returned on invoice {r.invoice} · {r.reason}</p><p>Applied to payable {format(r.payable_offset)} · Refund outstanding {format(r.refund_due)}</p>
      {Number(r.refund_due)>0 && <CommandForm endpoint="reconciliation/supplier-refunds/" label="Record verified supplier refund" build={f=>({...f,return_id:r.id})} onSaved={refresh}>
        <label>Received in<select name="account_id" required defaultValue=""><option value="">Choose an account</option>{accounts.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <Amount label="Refund received"/><label>Observed payment reference<input required name="reference" maxLength={100}/></label>
      </CommandForm>}</details>)}
    {query.data?.returns.length===0 && <p>No supplier returns recorded.</p>}
    <div className="paging"><button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-25))}>Previous</button>
      <button disabled={!query.data?.next_offset} onClick={()=>setOffset(query.data!.next_offset!)}>Next</button></div></section>;
}

export function SupplierList({session}:{session:Session}) {
  const rows=useQuery({queryKey:["suppliers",...scope(session)],queryFn:({signal})=>api<{suppliers:Supplier[]}>("reconciliation/suppliers/",undefined,undefined,signal)});
  return <section className="panel narrow"><h2>Suppliers</h2><CommandForm endpoint="reconciliation/suppliers/" label="Add supplier" onSaved={()=>void rows.refetch()}><label>Supplier name<input name="name" required maxLength={120}/></label></CommandForm>
    {rows.error && <p className="notice" role="alert">{errorMessage(rows.error)}</p>}<ul className="record-list">{rows.data?.suppliers.map(s=><li key={s.id}><div><strong>{s.name}</strong><small>{s.id}</small></div></li>)}</ul></section>;
}

export function Payables({session,accounts,day}:{session:Session;accounts:{id:string;name:string}[];day:string}) {
  const [offset,setOffset]=useState(0), [payOffset,setPayOffset]=useState(0);
  const [source,setSource]=useState("receipt_id"),[sourceId,setSourceId]=useState("");
  const purchaseSources=useQuery({queryKey:["creditor-purchases",...scope(session)],queryFn:({signal})=>api<{receipts:{id:string;product:string;reference:string;business_date:string}[]}>("stock-receipts/?limit=100",undefined,undefined,signal),enabled:session.permissions.includes("inventory")});
  const expenseSources=useQuery({queryKey:["creditor-expenses",...scope(session)],queryFn:({signal})=>api<{expenses:{id:string;description:string;funding:string;incurred:string}[]}>("expenses/?limit=100",undefined,undefined,signal),enabled:session.permissions.includes("expenses")});
  const choices=source==="receipt_id"?purchaseSources.data?.receipts.map(r=>({id:r.id,label:r.product+" · "+(r.reference || r.business_date)})):expenseSources.data?.expenses.filter(r=>r.funding==="payable").map(r=>({id:r.id,label:r.description+" · "+r.incurred}));
  const qs=useQuery({queryKey:["invoices",...scope(session),offset],queryFn:({signal})=>api<Totals>("reconciliation/invoices/?limit=25&offset="+offset,undefined,undefined,signal)});
  const supplierAccess=session.permissions.includes("inventory");
  const suppliers=useQuery({queryKey:["suppliers",...scope(session)],queryFn:({signal})=>api<{suppliers:Supplier[]}>("reconciliation/suppliers/",undefined,undefined,signal),enabled:supplierAccess});
  const payments=useQuery({queryKey:["supplier-payments",...scope(session),payOffset],queryFn:({signal})=>api<{payments:Payment[];next_offset:number|null}>("reconciliation/supplier-payments/?limit=25&offset="+payOffset,undefined,undefined,signal)});
  const format=(v:string)=>money(v,session.business.currency);
  const refresh=()=>{void qs.refetch();void payments.refetch();};
  return <>{supplierAccess && <SupplierList session={session}/>}<section className="panel"><h2>Creditors · Supplier balances</h2><p>See what the business owes, due dates and payments.</p>{qs.error && <p className="notice" role="alert">{errorMessage(qs.error)}</p>}
    {qs.data && <dl className="figures">{[["Payables control",qs.data.business_payables],["Assigned obligations",qs.data.assigned_to_suppliers],["Unassigned",qs.data.unassigned_payables]].map(([l,v])=><div key={l}><dt>{l}</dt><dd>{format(v)}</dd></div>)}</dl>}
    <div className="table-scroll"><table><thead><tr><th>Supplier</th><th>Invoice</th><th>Due</th><th>Amount</th><th>Outstanding</th><th>Days overdue</th></tr></thead><tbody>{qs.data?.invoices.map(i=><tr key={i.id}><td>{i.supplier}</td><td>{i.reference}</td><td>{i.due_date}</td><td>{format(i.principal)}</td><td>{format(i.outstanding)}</td><td>{i.days_overdue}</td></tr>)}</tbody></table></div>
    <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button className="secondary" disabled={!qs.data?.next_offset} onClick={()=>setOffset(qs.data!.next_offset!)}>Next</button></div></section>
    <div className="dual"><section className="panel"><h2>Assign an invoice</h2><CommandForm label="Link supplier invoice" endpoint="reconciliation/invoices/" build={f=>({supplier_id:f.supplier_id,reference:f.reference,issued_date:f.issued_date,due_date:f.due_date,[f.source]:f.source_id,...(f.amount ? {amount:f.amount}:{})})} onSaved={()=>{setSourceId("");setSource("receipt_id");refresh();}}>
      {supplierAccess ? <label>Supplier<select name="supplier_id" required defaultValue=""><option value="">Choose a supplier</option>{suppliers.data?.suppliers.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label> : <label>Supplier identifier<input name="supplier_id" required/></label>}
      <label>Source<select name="source" value={source} onChange={e=>{setSource(e.target.value);setSourceId("");}}><option value="receipt_id">Stock purchase</option><option value="expense_id">Payable expense</option></select></label>{Boolean(choices?.length) && <label>Choose a recent record<select value={choices?.some(r=>r.id===sourceId)?sourceId:""} onChange={e=>setSourceId(e.target.value)}><option value="">Choose a purchase or payable expense</option>{choices?.map(r=><option key={r.id} value={r.id}>{r.label}</option>)}</select></label>}<label>Source identifier<input name="source_id" required value={sourceId} onChange={e=>setSourceId(e.target.value)}/></label>
      <label>Invoice reference<input required name="reference" maxLength={100}/></label><label>Issue date<input name="issued_date" required type="date" max={day} defaultValue={day}/></label><label>Due date<input name="due_date" required type="date"/></label>
      <label>Invoice amount (blank uses remaining payable)<input name="amount" inputMode="decimal"/></label></CommandForm></section>
    <section className="panel"><h2>Pay a supplier</h2><CommandForm label="Record supplier payment" endpoint="reconciliation/supplier-payments/" onSaved={refresh}>
      <label>Outstanding invoice<select name="invoice_id" required defaultValue=""><option value="">Choose an invoice</option>{qs.data?.invoices.filter(i=>Number(i.outstanding)>0).map(i=><option key={i.id} value={i.id}>{i.supplier} · {i.reference} · {format(i.outstanding)}</option>)}</select></label>
      <label>Paid from<select name="account_id" required defaultValue=""><option value="">Choose an account</option>{accounts.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label><Amount/><label>Payment reference<input name="reference" required maxLength={100}/></label></CommandForm></section></div>
    <VendorReturns session={session} invoices={qs.data?.invoices ?? []} accounts={accounts} onChange={refresh}/>
    <section className="panel"><h2>Supplier payments</h2>{payments.error && <p className="notice" role="alert">{errorMessage(payments.error)}</p>}<ul className="record-list">{payments.data?.payments.map(p=><li key={p.id}><div><strong>{p.reference}</strong><small>{p.date}</small></div><span>{format(p.amount)}</span></li>)}</ul>
    <div className="paging"><button className="secondary" disabled={!payOffset} onClick={()=>setPayOffset(payOffset-25)}>Previous</button><button className="secondary" disabled={!payments.data?.next_offset} onClick={()=>setPayOffset(payments.data!.next_offset!)}>Next</button></div></section></>;
}
