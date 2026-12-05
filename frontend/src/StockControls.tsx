import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, decimalText, errorMessage, money, scope, type Product, type Session } from "./api";
import { CommandForm, Reauth } from "./CommandForm";
import { SupplierList } from "./Suppliers";
import { EvidenceUpload } from "./Investigations";

export type StockTool="Stock count"|"Adjustments"|"Units"|"Shared delivery"|"Catalog settings"|"Suppliers"|"Receipt history";
type Unit={id:string;name:string;symbol:string;dimension:string};
type Observation={id:string;product_id:string;counted:string;book_quantity:string;note:string;business_date:string};
type Adjustment={id:string;product_id:string;kind:string;reason:string;quantity_delta:string;value_delta:string;business_date:string};
type Props={tool:StockTool;products:Product[];session:Session;refresh:()=>Promise<void>};

function ProductSelect({products,name="product_id",label="Product"}:{products:Product[];name?:string;label?:string}) {
  return <label>{label}<select required defaultValue="" name={name}><option value="">Choose a product</option>{products.map(p=><option value={p.id} key={p.id}>{p.name} · {p.sku} ({p.unit})</option>)}</select></label>;
}
function UnitSelect({units,name,label,required=true}:{units:Unit[];name:string;label:string;required?:boolean}) {
  return <label>{label}<select name={name} required={required} defaultValue=""><option value="">{required ? "Choose a unit":"Product base unit"}</option>{units.map(u=><option key={u.id} value={u.id}>{u.name} ({u.symbol})</option>)}</select></label>;
}

function Batch({products,refresh}:{products:Product[];refresh:()=>Promise<void>}) {
  const [count,setCount]=useState(2);
  const [posted,setPosted]=useState<{id:string;allocation_method:string;receipts:{id:string;product_id:string;landed_cost:string}[]}>();
  return <section className="panel narrow"><h2>Shared delivery costs</h2><p>The server allocates the shared charge across the purchase lines by relative purchase value.</p>
    <CommandForm<NonNullable<typeof posted>> label="Post shared delivery" endpoint="purchase-batches/" build={f=>({
      reference:f.reference,shared_cost:f.shared_cost,description:f.description,
      items:Array.from({length:count},(_,i)=>({product_id:f["product"+i],quantity:f["quantity"+i],purchase_cost:f["purchase"+i]})),
    })} onSaved={r=>{setPosted(r);setCount(2);void refresh();}}>
    <label>Purchase reference<input name="reference" required maxLength={100}/></label><label>Acquisition charge description<input name="description" required maxLength={100}/></label>
    <label>Shared acquisition cost<input name="shared_cost" required inputMode="decimal"/></label>
    {Array.from({length:count},(_,i)=><fieldset key={i}><legend>Purchase line {i+1}</legend><ProductSelect products={products} name={"product"+i}/><label>Quantity in base units<input required inputMode="decimal" name={"quantity"+i}/></label><label>Net purchase cost<input required inputMode="decimal" name={"purchase"+i}/></label></fieldset>)}
    <div className="actions">{count<Math.min(50,products.length) && <button type="button" className="secondary" onClick={()=>setCount(count+1)}>Add purchase line</button>}{count>2 && <button type="button" className="secondary" onClick={()=>setCount(count-1)}>Remove last line</button>}</div></CommandForm>
    {posted && <div><h3>Confirmed allocation</h3><ul>{posted.receipts.map(r=><li key={r.id}>{products.find(p=>p.id===r.product_id)?.name} · Allocated {r.landed_cost} · Receipt {r.id}</li>)}</ul></div>}</section>;
}

function ReceiptHistory({session}:{session:Session}) {
  const [offset,setOffset]=useState(0);
  type Receipt={id:string;reference:string;business_date:string;product:string;unit:string;quantity:string;purchase_cost:string;purchase_discount:string;landed_charges:string;evidence_ids:string[]};
  const query=useQuery({queryKey:["receipt-history",...scope(session),offset],queryFn:({signal})=>
    api<{receipts:Receipt[];next_offset:number|null}>("stock-receipts/?limit=25&offset="+offset,undefined,undefined,signal)});
  if(query.isError)return <p role="alert">{errorMessage(query.error)}</p>;
  if(!query.data)return <p role="status">Loading stock receipts…</p>;
  return <section className="panel"><h2>Receipt history</h2>
    {query.data.receipts.map(row=><details key={row.id}><summary>{row.product} · {decimalText(row.quantity)} {row.unit} · {row.business_date}</summary>
      <p>{row.reference} · Receipt <code>{row.id}</code></p><p>Net purchase {money(row.purchase_cost,session.business.currency)} · Supplier discount {money(row.purchase_discount,session.business.currency)} · Acquisition costs {money(row.landed_charges,session.business.currency)}</p>
      {row.evidence_ids.map((id,i)=><p key={id}><a href={"/api/v1/evidence/"+id+"/"}>View document {i+1}</a></p>)}
      <EvidenceUpload kind="receipt_id" id={row.id} onSaved={()=>void query.refetch()}/></details>)}
    {!query.data.receipts.length && <p>No receipts in this view.</p>}<div className="paging">
      <button disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button>
      <button disabled={query.data.next_offset===null} onClick={()=>setOffset(query.data!.next_offset!)}>Next</button></div></section>;
}

export function StockControls({tool,products,session,refresh}:Props) {
  const tracked=products.filter(p=>p.tracks_stock),[kind,setKind]=useState("loss"),[archived,setArchived]=useState(false),[editable,setEditable]=useState("");
  const [offset,setOffset]=useState(0);
  const units=useQuery({queryKey:["units",...scope(session)],queryFn:({signal})=>api<{units:Unit[]}>("units/",undefined,undefined,signal),enabled:["Units","Adjustments","Stock count","Catalog settings"].includes(tool)});
  const conversions=useQuery({queryKey:["conversions",...scope(session)],queryFn:({signal})=>api<{conversions:{id:string;from_id:string;to_id:string;factor:string}[]}>("unit-conversions/",undefined,undefined,signal),enabled:tool==="Units"});
  const observations=useQuery({queryKey:["observations",...scope(session),offset],queryFn:({signal})=>api<{observations:Observation[];next_offset:number|null}>("stock-observations/?limit=25&offset="+offset,undefined,undefined,signal),enabled:tool==="Stock count" || tool==="Adjustments"});
  const adjustments=useQuery({queryKey:["adjustments",...scope(session),offset],queryFn:({signal})=>api<{adjustments:Adjustment[];next_offset:number|null}>("stock-adjustments/?limit=25&offset="+offset,undefined,undefined,signal),enabled:tool==="Adjustments"});
  const inactive=useQuery({queryKey:["archived",...scope(session),offset],queryFn:({signal})=>api<{products:Product[];next_offset:number|null}>("products/?archived=1&limit=25&offset="+offset,undefined,undefined,signal),enabled:archived && tool==="Catalog settings"});
  const visible=archived ? inactive.data?.products ?? []:products;
  const product=visible.find(p=>p.id===editable);
  const errors=units.error || conversions.error || observations.error || adjustments.error || inactive.error;
  const unitRows=units.data?.units ?? [];
  const productName=(id:string)=>products.find(p=>p.id===id)?.name ?? id;
  const unitName=(id:string)=>unitRows.find(u=>u.id===id)?.name ?? id;
  if(tool==="Suppliers")return <SupplierList session={session}/>;
  if(tool==="Receipt history")return <ReceiptHistory session={session}/>;
  if(tool==="Shared delivery")return <Batch products={tracked} refresh={refresh}/>;
  const next=tool==="Stock count" ? observations.data?.next_offset : tool==="Adjustments" ? adjustments.data?.next_offset : archived ? inactive.data?.next_offset : null;
  return <>{errors && <p className="notice" role="alert">{errorMessage(errors)}</p>}
    {tool==="Stock count" && <section className="panel narrow"><h2>Submit physical stock observation</h2><p>An authorised stock adjustment reconciles a difference after review.</p>
      <CommandForm endpoint="stock-observations/" label="Record observation" build={f=>({product_id:f.product_id,quantity:f.quantity,note:f.note,...(f.unit_id ? {unit_id:f.unit_id}:{})})} onSaved={()=>void observations.refetch()}>
        <ProductSelect products={tracked}/><UnitSelect units={unitRows} name="unit_id" label="Count unit" required={false}/><label>Observed quantity<input name="quantity" required inputMode="decimal"/></label><label>Observation note<input name="note" maxLength={240}/></label></CommandForm>
      <ul className="record-list">{observations.data?.observations.map(o=><li key={o.id}><div><strong>{productName(o.product_id)}</strong><small>{o.business_date} · {o.note}</small></div><span>Counted {decimalText(o.counted)} · Book {decimalText(o.book_quantity)}</span></li>)}</ul></section>}
    {tool==="Adjustments" && <><Reauth/><section className="panel narrow"><h2>Post stock adjustment</h2><CommandForm endpoint="stock-adjustments/" label="Post stock adjustment" build={f=>({product_id:f.product_id,quantity:f.quantity,kind,reason:f.reason,...(kind==="gain" ? {unit_cost:f.unit_cost}:{}),...(f.observation_id ? {observation_id:f.observation_id}:{})})} onSaved={()=>{void adjustments.refetch();void refresh();}}>
      <ProductSelect products={tracked}/><label>Adjustment type<select value={kind} onChange={e=>setKind(e.target.value)}>{["loss","damage","expiry","leakage","gain"].map(v=><option key={v}>{v}</option>)}</select></label>
      <label>Adjustment quantity in base units<input name="quantity" required inputMode="decimal"/></label>{kind==="gain" && <label>Documented unit cost<input required name="unit_cost" inputMode="decimal"/></label>}
      <label>Observation (optional)<select name="observation_id"><option value="">Independent adjustment</option>{observations.data?.observations.map(o=><option key={o.id} value={o.id}>{productName(o.product_id)} · {o.business_date} · Counted {o.counted}</option>)}</select></label><label>Reason<input name="reason" required maxLength={240}/></label></CommandForm>
      <ul className="record-list">{adjustments.data?.adjustments.map(a=><li key={a.id}><div><strong>{productName(a.product_id)} · {a.kind}</strong><small>{a.business_date} · {a.reason}</small></div><span>{decimalText(a.quantity_delta)} · {money(a.value_delta,session.business.currency)}</span></li>)}</ul></section></>}
    {tool==="Units" && <><div className="dual"><section className="panel"><h2>Measurement unit</h2><CommandForm endpoint="units/" label="Create unit" onSaved={()=>void units.refetch()}><label>Name<input name="name" required maxLength={40}/></label><label>Symbol<input name="symbol" required maxLength={24}/></label><label>Dimension<input name="dimension" required maxLength={32} placeholder="e.g. volume"/></label></CommandForm></section>
      <section className="panel"><h2>Unit conversion</h2><CommandForm endpoint="unit-conversions/" label="Save conversion" onSaved={()=>void conversions.refetch()}><UnitSelect name="from_id" label="From unit" units={unitRows}/><UnitSelect name="to_id" label="To unit" units={unitRows}/><label>Destination units per source unit<input name="factor" required inputMode="decimal"/></label></CommandForm></section></div>
      <section className="panel"><h2>Conversion factors</h2><ul className="record-list">{conversions.data?.conversions.map(c=><li key={c.id}><strong>1 {unitName(c.from_id)}</strong><span>{decimalText(c.factor)} {unitName(c.to_id)}</span></li>)}</ul></section></>}
    {tool==="Catalog settings" && <section className="panel narrow"><h2>Catalog settings</h2><label className="checkbox"><input type="checkbox" checked={archived} onChange={e=>{setArchived(e.target.checked);setEditable("");setOffset(0);}}/>Show archived products</label>
      <label>Product<select value={editable} onChange={e=>setEditable(e.target.value)}><option value="">Choose a product</option>{visible.map(p=><option key={p.id} value={p.id}>{p.name} · {p.sku}</option>)}</select></label>
      {product && <CommandForm key={product.id} endpoint="catalog/update/" label="Save product settings" build={f=>({product_id:product.id,name:f.name,barcode:f.barcode,active:f.active==="on",...(product.tracks_stock ? {reorder_threshold:f.threshold || null}:{}),...("tank_capacity" in f ? {tank_capacity:f.tank_capacity || null}:{})})} onSaved={()=>{setEditable("");void refresh();if(archived)void inactive.refetch();}}>
      <label>Name<input name="name" required defaultValue={product.name}/></label><label>Barcode<input name="barcode" maxLength={64} defaultValue={product.barcode ?? ""}/></label>{product.tracks_stock && <label>Reorder threshold<input name="threshold" inputMode="decimal" defaultValue={product.reorder_threshold ?? ""}/></label>}
      {product.tracks_stock && unitRows.some(u=>u.id===product.unit_id && u.dimension==="volume") && <label>Tank capacity in {product.unit}<input name="tank_capacity" inputMode="decimal" defaultValue={product.tank_capacity ?? ""}/></label>}
      <label className="checkbox"><input type="checkbox" name="active" defaultChecked={product.active!==false}/>Active for sales</label></CommandForm>}</section>}
    {(offset>0 || next!=null) && <div className="paging"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button className="secondary" disabled={next==null} onClick={()=>setOffset(next!)}>Next</button></div>}
  </>;
}
