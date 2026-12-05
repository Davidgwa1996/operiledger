import { lazy, Suspense, useRef, useState, type FormEvent, type ReactNode } from "react";
import type { StockTool } from "./StockControls";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, Package, Plus, Search } from "lucide-react";
import { api, ApiError, decimalText, errorMessage, money, scope, type Journal, type Member, type Product, type Sale, type Session } from "./api";
import { Receipt } from "./SaleForm";
import { CommandForm, Reauth } from "./CommandForm";
import { ReplacementForm, ReturnForm, ReturnHistory } from "./Returns";
const StockControls=lazy(()=>import("./StockControls").then(module=>({default:module.StockControls})));

type Shared = {session: Session; products: Product[]; refresh: () => Promise<void>};
type InventoryAction = "product" | "receipt" | "price";

function fields(event: FormEvent<HTMLFormElement>) {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string,string>;
}

export function Inventory({session, products, refresh}: Shared) {
  const [action,setAction] = useState<InventoryAction>();
  const [tool,setTool]=useState<StockTool>();
  const [search,setSearch] = useState("");
  const [note,setNote] = useState("");
  const [busy,setBusy] = useState(false);
  const [uncertain,setUncertain] = useState(false);
  const intent = useRef<{path:string; body:object; key:string} | null>(null);
  const lock = useRef(false);
  const allowed = session.permissions.includes("inventory");
  function select(kind:InventoryAction) {setTool(undefined);setAction(kind);setNote("");}
  async function submit(event:FormEvent<HTMLFormElement>) {
    const data=fields(event); if(lock.current) return;
    const product=products.find(p=>p.id===data.product_id);
    let path:string, body:object;
    if(action==="product") {
      path="products/";body={sku:data.sku.trim(),name:data.name.trim(),unit:data.unit.trim(),price:data.price,quantity_precision:Number(data.precision),tracks_stock:data.tracks==="on"};
    } else if(action==="price") {
      path="prices/";body={product_id:data.product_id,price:data.price,price_version:product?.price_version};
    } else {
      const charges = [
        {description: "Inbound transport", amount: data.transport},
        {description: "Loading and handling", amount: data.handling},
        {description: "Other acquisition costs", amount: data.landed_cost},
      ].filter(charge => charge.amount && !/^0+([.]0+)?$/.test(charge.amount));
      path="stock-receipts/";body={product_id:data.product_id,kind:data.kind,quantity:data.quantity,purchase_cost:data.purchase_cost,charges,reference:data.reference || "",
        ...(data.purchase_discount ? {purchase_discount:data.purchase_discount} : {}), ...(data.purchase_date ? {purchase_date:data.purchase_date} : {})};
    }
    intent.current ??= {path,body,key:crypto.randomUUID()};
    const command=intent.current;lock.current=true;setBusy(true);setNote("");
    try {
      const result=await api<{id:string}>(command.path,command.body,command.key);
      setNote("Confirmed " + (action==="receipt" ? "stock receipt" : action==="price" ? "price change" : "product") + " · " + result.id);
      intent.current=null;setUncertain(false);setAction(undefined);await refresh();
    } catch(err) {
      if(err instanceof ApiError && err.status>=400 && err.status<500) {intent.current=null;setUncertain(false);void refresh();}
      else setUncertain(true);
      setNote(errorMessage(err));
    } finally {lock.current=false;setBusy(false);}
  }
  const filtered=products.filter(p=>(p.name+" "+p.sku+" "+(p.barcode ?? "")).toLowerCase().includes(search.toLowerCase()));
  const tools:StockTool[]=[...(session.permissions.includes("observations") ? ["Stock count" as const]:[]),...(allowed ? ["Receipt history","Catalog settings","Adjustments","Units","Suppliers",...(products.filter(p=>p.tracks_stock).length>=2 ? ["Shared delivery"]:[])] as StockTool[]:[])];
  return <><section className="panel"><div className="panel-heading"><h2>Active products</h2>{allowed && <div className="actions">
    <button disabled={busy || uncertain} onClick={()=>select("product")}><Plus size={15}/>Add product</button>
    <button disabled={busy || uncertain || !products.some(p=>p.tracks_stock)} className="secondary" onClick={()=>select("receipt")}>Receive stock</button>
    <button disabled={busy || uncertain || !products.length} className="secondary" onClick={()=>select("price")}>Change price</button></div>}</div>
    <label className="search"><Search size={17}/><input type="search" aria-label="Search products" placeholder="Search products or SKU" value={search} onChange={e=>setSearch(e.target.value)}/></label>
    {filtered.length ? <div className="table-scroll"><table><thead><tr><th>Product</th><th>Unit</th><th>Selling price</th><th>Available</th></tr></thead><tbody>{filtered.map(p=><tr key={p.id}><td><strong>{p.name}</strong><small>{p.sku}</small></td><td>{p.unit}</td><td>{money(p.price,session.business.currency)}</td><td>{p.tracks_stock ? decimalText(p.available ?? "0") : "Service"}</td></tr>)}</tbody></table></div> : <div className="empty"><Package/><p>{search ? "No matching products." : "No active products yet."}</p></div>}
    </section>{tools.length>0 && <div className="actions">{tools.map(t=><button className="secondary" disabled={uncertain || busy} aria-pressed={tool===t} key={t} onClick={()=>{setAction(undefined);setTool(t);setNote("");}}>{t}</button>)}</div>}
    {tool && <Suspense fallback={<p>Loading inventory controls…</p>}><StockControls key={tool} tool={tool} session={session} products={products} refresh={refresh}/></Suspense>}
    {note && <p className="notice" role="status">{note}</p>}
    {allowed && action && <section className="panel narrow"><h2>{action==="product" ? "Create product" : action==="receipt" ? "Receive stock" : "Change selling price"}</h2>
      <form key={action} onSubmit={submit}><fieldset disabled={busy || uncertain}>
        {action==="product" ? <><label>Product name<input name="name" required maxLength={120}/></label><label>SKU<input name="sku" required maxLength={64}/></label><label>Unit<input name="unit" required placeholder="e.g. litres" maxLength={40}/></label>
          <label>Quantity decimal places<input name="precision" defaultValue="3" type="number" min={0} max={6} required/></label><label className="checkbox"><input type="checkbox" name="tracks" defaultChecked/>Track stock</label></> :
          <label>Product<select name="product_id" required defaultValue=""><option value="">Choose a product</option>{products.filter(p=>action==="price" || p.tracks_stock).map(p=><option key={p.id} value={p.id}>{p.name} · {p.sku}</option>)}</select></label>}
        {action!=="receipt" ? <label>Selling price<input name="price" required inputMode="decimal"/></label> :
          <><label>Receipt type<select name="kind"><option value="purchase">Purchase</option><option value="opening">Opening stock</option></select></label><label>Quantity<input name="quantity" required inputMode="decimal"/></label>
          <label>Total purchase cost<input name="purchase_cost" required inputMode="decimal"/></label>
          <label>Supplier discount on this purchase<input name="purchase_discount" inputMode="decimal"/></label>
          <label>Purchase date<input name="purchase_date" type="date"/></label>
          <fieldset><legend>Acquisition costs</legend><label>Inbound transport<input name="transport" inputMode="decimal"/></label>
          <label>Loading and handling<input name="handling" inputMode="decimal"/></label>
          <label>Other qualifying costs<input name="landed_cost" inputMode="decimal"/></label></fieldset>
          <label>Reference<input name="reference" maxLength={100}/></label></>}
      </fieldset><div className="actions"><button disabled={busy}>{uncertain ? "Retry same submission" : action==="product" ? "Create product" : action==="receipt" ? "Record receipt" : "Save price"}</button>
        {!uncertain && <button type="button" className="secondary" disabled={busy} onClick={()=>setAction(undefined)}>Cancel</button>}</div></form></section>}</>;
}

export function Team({session}: {session:Session}) {
  const [note,setNote]=useState(""), [token,setToken]=useState(""),[busy,setBusy]=useState(false);
  const [editing,setEditing]=useState<Member>();
  const members=useQuery({queryKey:["members",...scope(session)],queryFn:({signal})=>api<{results:Member[]}>("auth/members",undefined,undefined,signal),retry:false});
  async function submit(path:string, body:object, onDone?:(r:Record<string,unknown>)=>void) {
    setBusy(true);setNote("");setToken("");
    try {const r=await api<Record<string,unknown>>(path,body);onDone?.(r);setNote("Confirmed.");await members.refetch();}
    catch(error){setNote(errorMessage(error));}finally{setBusy(false);}
  }
  const grants=["inventory","reports","expenses","approve_expenses","reconcile","investigations","employees","corrections","periods","cycles","exports","credit","settings","discounts"];
  return <><div className="dual"><section className="panel"><h2>Invite a team member</h2><form onSubmit={e=>{const d=fields(e);void submit("auth/invitations",{email:d.email,role:d.role},r=>setToken(String(r.token)));}}>
    <label>Email<input name="email" type="email" required/></label><label>Role<select name="role"><option value="employee">Employee</option>{session.role==="owner" && <option value="manager">Manager</option>}</select></label>
    <button disabled={busy}>Create invitation</button></form>{token && <p className="notice">Share this token privately with the invited person.<code className="token">{token}</code></p>}</section>
    <section className="panel"><h2>Confirm your identity</h2><p>Privileged changes require recent authentication.</p><form onSubmit={e=>{const form=e.currentTarget,d=fields(e);void submit("auth/reauth",{password:d.password,code:d.code},()=>form.reset());}}>
    <label>Password<input name="password" type="password" required autoComplete="current-password"/></label><label>Authentication code<input name="code" required autoComplete="one-time-code"/></label><button disabled={busy} className="secondary">Confirm identity</button></form></section></div>
    {note && <p className="notice" role="status">{note}</p>}<section className="panel"><h2>Team members</h2>{members.isError ? <p role="alert">{errorMessage(members.error)}</p> : <ul className="record-list">{members.data?.results.map(m=><li key={m.id}><div><strong>{m.name || m.email}</strong><small>{m.email} · {m.role} · {m.status}</small></div>
    {m.role!=="owner" && m.id!==session.membership_id && (session.role==="owner" || m.role==="employee") && <button className="secondary" onClick={()=>setEditing(m)}>Review</button>}</li>)}</ul>}</section>
    {editing && <section className="panel narrow"><h2>Review {editing.name || editing.email}</h2><form key={editing.id} onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);void submit("auth/members/"+editing.id,{status:d.get("status"),...(editing.role==="manager" ? {permissions:d.getAll("grant")} : {})},()=>setEditing(undefined));}}>
      <label>Account status<select name="status" defaultValue={editing.status}>{["approved","pending","rejected","suspended","revoked"].map(s=><option key={s}>{s}</option>)}</select></label>
      {editing.role==="manager" && <fieldset><legend>Individual permissions</legend>{grants.map(g=><label className="checkbox" key={g}><input type="checkbox" name="grant" value={g} defaultChecked={editing.permissions.includes(g)}/>{g.replace("_"," ")}</label>)}</fieldset>}
      <div className="actions"><button disabled={busy}>Save decision</button><button type="button" className="secondary" onClick={()=>setEditing(undefined)}>Cancel</button></div></form></section>}</>;
}

function Paging({offset,next,setOffset}: {offset:number;next:number|null;setOffset:(n:number)=>void}) {
  return <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-25))}><ArrowLeft size={15}/>Previous</button><button className="secondary" disabled={next===null} onClick={()=>next!==null && setOffset(next)}>Next<ArrowRight size={15}/></button></div>;
}

export function Records({session,kind,day,products=[],online=true}: {session:Session;kind:"sales"|"journals";day:string;products?:Product[];online?:boolean}) {
  const [offset,setOffset]=useState(0);
  const [history,setHistory]=useState(false);
  const query=useQuery({queryKey:[kind,...scope(session),day,offset],queryFn:({signal})=>api<{sales?:Sale[];journals?:Journal[];next_offset:number|null}>(kind+"/?limit=25&offset="+offset,undefined,undefined,signal),retry:false,refetchInterval:5000,refetchIntervalInBackground:false});
  let rows: ReactNode[] = [];
  if(query.data){
    if(kind==="sales") rows=(query.data.sales ?? []).map(s=><details key={s.id}><summary><div><strong>{money(s.total,s.currency)}{s.voided ? " · Voided" : ""}</strong><small>{s.business_date} · {s.id}</small></div></summary><Receipt sale={s} business={session.business.name} hasLogo={session.business.has_logo}/>
      {session.permissions.includes("investigations") && <Link className="inline-link" to={"/investigations?tab=new&type=sale&source="+s.id}>Investigate sale</Link>}
      {!s.voided && session.permissions.includes("corrections") && (Number(s.credit_at_sale ?? 0)===0 || session.permissions.includes("credit")) && <ReturnForm sale={s} onSaved={()=>void query.refetch()}/>}
      {!s.voided && session.permissions.includes("corrections") && Number(s.credit_at_sale ?? 0)===0 && <ReplacementForm sale={s} session={session} products={products} online={online} onSaved={async()=>{await query.refetch();}}/>}
      {!s.voided && session.permissions.includes("corrections") && s.payments.length===1 && <details><summary>Correct undelivered quantity</summary><Reauth/><CommandForm endpoint="corrections/" label="Post linked correction" build={f=>({...f,sale_id:s.id,stock_status:"never_delivered"})} onSaved={()=>void query.refetch()}>
        <label>Product<select name="product_id" required defaultValue=""><option value="">Choose a line</option>{s.items.map(i=><option key={i.product_id} value={i.product_id}>{i.name} · {decimalText(i.quantity)} {i.unit}</option>)}</select></label><label>Correct quantity actually delivered<input name="corrected_quantity" required inputMode="decimal"/></label><label>Reason for correction<textarea name="reason" required/></label></CommandForm></details>}
      {!s.voided && session.permissions.includes("corrections") && Number(s.credit_at_sale ?? 0)===0 && <details><summary>Void undelivered duplicate sale</summary><Reauth/><CommandForm endpoint="sale-voids/" label="Void duplicate sale" build={f=>({sale_id:s.id,kind:"duplicate",stock_status:"never_delivered",reason:f.reason})} onSaved={()=>void query.refetch()}>
        <label>Reason for voiding<textarea name="reason" required maxLength={240}/></label></CommandForm></details>}
      {!s.voided && session.permissions.includes("corrections") && s.payments.some(p=>p.id && !p.revised_method) && <details><summary>Reclassify payment method</summary><Reauth/><CommandForm endpoint="tender-changes/" label="Save payment method" build={f=>({payment_id:f.payment_id,method:f.method,reference:f.reference ?? "",reason:f.reason})} onSaved={()=>void query.refetch()}>
        <label>Payment<select name="payment_id" required defaultValue="">{s.payments.filter(p=>p.id && !p.revised_method).map(p=><option key={p.id} value={p.id}>{p.method.replace("_"," ")} · {money(p.amount,s.currency)}</option>)}</select></label>
        <label>Revised method<select name="method" required defaultValue="mobile_money"><option value="cash">Cash</option><option value="mobile_money">Mobile money</option><option value="bank">Bank transfer</option><option value="card">Card</option></select></label>
        <label>Reference (required for non-cash)<input name="reference" maxLength={100}/></label>
        <label>Reason<input name="reason" required maxLength={240}/></label></CommandForm></details>}
      </details>);
    else rows=(query.data.journals ?? []).map(j=><details key={j.id}><summary><div><strong>{j.source.replace("_"," ")}</strong><small>{j.business_date} · {j.source_id}</small></div></summary><div className="table-scroll"><table><thead><tr><th>Account</th><th>Debit</th><th>Credit</th></tr></thead><tbody>{j.lines.map((l,i)=><tr key={i}><td>{l.account}</td><td>{l.debit}</td><td>{l.credit}</td></tr>)}</tbody></table></div></details>);
  }
  return <section className="panel"><h2>{kind==="sales" ? "Confirmed sales" : "Posted entries"}</h2>{query.isError ? <p role="alert">{errorMessage(query.error)}</p> : query.isPending ? <p>Loading records…</p> : rows.length ? rows : <p className="empty">No records in this view.</p>}
    <Paging offset={offset} next={query.data?.next_offset ?? null} setOffset={setOffset}/>
    {kind==="sales" && session.permissions.includes("corrections") && <><button className="secondary" aria-expanded={history} onClick={()=>setHistory(!history)}>Review returns, refunds and corrections</button>{history && <ReturnHistory session={session}/>}</>}</section>;
}
