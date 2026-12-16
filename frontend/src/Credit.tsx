import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, errorMessage, money, scope, type Session } from "./api";
import { Amount, CommandForm, Reauth } from "./CommandForm";

type Customer={id:string;name:string;credit_limit?:string;terms_days?:number};
type Obligation={id:string;customer:string;principal:string;outstanding:string;due_date:string;days_overdue:number};

export function CreditCustomer({session,customer,onChange}:{session:Session;customer:string;onChange:(id:string)=>void}) {
  const [search,setSearch]=useState("");
  const found=useQuery({queryKey:["credit-customers",...scope(session),search],queryFn:({signal})=>api<{customers:Customer[]}>("customers/?q="+encodeURIComponent(search)+"&limit=100",undefined,undefined,signal)});
  return <><label>Find approved customer<input type="search" value={search} onChange={e=>{setSearch(e.target.value);onChange("");}}/></label>
    <label>Credit customer<select required value={customer} onChange={e=>onChange(e.target.value)}><option value="">Choose an approved customer</option>{found.data?.customers.map(c=><option value={c.id} key={c.id}>{c.name}</option>)}</select></label>
    {found.isError && <p className="notice" role="alert">{errorMessage(found.error)}</p>}</>;
}

export function Credit({session}:{session:Session}) {
  const [offset,setOffset]=useState(0),[selected,setSelected]=useState("");
  const [customerSearch,setCustomerSearch]=useState(""),[customerOffset,setCustomerOffset]=useState(0);
  const customers=useQuery({queryKey:["debtor-directory",...scope(session),customerSearch,customerOffset],queryFn:({signal})=>api<{customers:Customer[];next_offset:number|null}>("customers/?limit=25&offset="+customerOffset+"&q="+encodeURIComponent(customerSearch),undefined,undefined,signal)});
  const debts=useQuery({queryKey:["obligations",...scope(session),offset],queryFn:({signal})=>api<{obligations:Obligation[];next_offset:number|null}>("credit/obligations/?limit=25&offset="+offset,undefined,undefined,signal)});
  const format=(s:string)=>money(s,session.business.currency);
  return <><Reauth/><div className="dual"><section className="panel"><h2>Add a debtor / customer</h2><p>Set the credit limit and payment terms, then choose this customer when recording a credit sale.</p><CommandForm endpoint="customers/" label="Approve credit terms" build={f=>({...f,terms_days:Number(f.terms_days)} )} onSaved={()=>void customers.refetch()}>
    <label>Customer name<input required name="name" maxLength={120}/></label><Amount name="credit_limit" label="Credit limit"/><label>Term in days<input name="terms_days" type="number" required min={0} max={365}/></label>
    </CommandForm></section><section className="panel"><h2>Record a repayment</h2><CommandForm label="Report repayment" endpoint="credit/repayments/" build={f=>({...f,obligation_id:selected})} onSaved={()=>{setSelected("");void debts.refetch();}}>
    <label>Outstanding obligation<select required value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Choose an obligation</option>{debts.data?.obligations.filter(o=>Number(o.outstanding)>0).map(o=><option key={o.id} value={o.id}>{o.customer} · {o.due_date} · {format(o.outstanding)}</option>)}</select></label>
    <Amount/><label>Method<select name="method">{["cash","bank","mobile_money","card"].map(m=><option value={m} key={m}>{m.replace("_"," ")}</option>)}</select></label><label>Payment reference<input name="reference" maxLength={100}/></label>
    </CommandForm></section></div><section className="panel"><h2>Customer directory</h2><label>Search customers<input type="search" value={customerSearch} onChange={e=>{setCustomerSearch(e.target.value);setCustomerOffset(0);}}/></label>
    {customers.isError ? <p role="alert">{errorMessage(customers.error)}</p> : <ul className="record-list">{customers.data?.customers.map(c=><li key={c.id}><div><strong>{c.name}</strong><small>{c.terms_days} days to pay</small></div><span>{c.credit_limit!==undefined?format(c.credit_limit):"—"}</span></li>)}</ul>}
    {customers.data?.customers.length===0 && <p>No approved customers yet.</p>}<div className="paging"><button className="secondary" disabled={!customerOffset} onClick={()=>setCustomerOffset(Math.max(0,customerOffset-25))}>Previous customers</button><button className="secondary" disabled={customers.data?.next_offset==null} onClick={()=>setCustomerOffset(customers.data!.next_offset!)}>Next customers</button></div></section><section className="panel"><h2>Debtors · Outstanding balances</h2><p>A credit sale creates the debt. A repayment is recorded and reconciled without counting it as a second sale.</p>
    {debts.isError ? <p className="notice" role="alert">{errorMessage(debts.error)}</p> : <div className="table-scroll"><table><thead><tr><th>Customer</th><th>Due</th><th>Original amount</th><th>Outstanding</th><th>Days overdue</th></tr></thead><tbody>{debts.data?.obligations.map(o=><tr key={o.id}><td>{o.customer}</td><td>{o.due_date}</td><td>{format(o.principal)}</td><td>{format(o.outstanding)}</td><td>{o.days_overdue}</td></tr>)}</tbody></table></div>}
    <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button className="secondary" disabled={!debts.data?.next_offset} onClick={()=>setOffset(debts.data!.next_offset!)}>Next</button></div></section></>;
}
