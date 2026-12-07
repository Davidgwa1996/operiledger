import { lazy, Suspense, useRef, useState, type FormEvent, type ReactNode } from "react";
import { motion, useReducedMotion } from "motion/react";
import type { StockTool } from "./StockControls";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, Archive, LockKeyhole, Package, Pencil, Plus, Search } from "lucide-react";
import { api, ApiError, amountFromCents, centsPreview, decimalText, errorMessage, money, scope, type Journal, type Member, type Product, type Sale, type Session } from "./api";
import { Receipt } from "./SaleForm";
import { CommandForm, Reauth } from "./CommandForm";
import { multiplyQuantity, presets, standardGroup, units } from "./ProductPresets";
import { ReplacementForm, ReturnForm, ReturnHistory } from "./Returns";
const StockControls=lazy(()=>import("./StockControls").then(module=>({default:module.StockControls})));

type Shared = {session: Session; products: Product[]; refresh: () => Promise<void>};
type InventoryAction = "product" | "receipt" | "price";

function weightPreview(count:string,weight:string) {
  try {return decimalText(multiplyQuantity(count,weight));} catch {return "—";}
}

function fields(event: FormEvent<HTMLFormElement>) {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string,string>;
}

export function Inventory({session, products, refresh}: Shared) {
  const reducedMotion=useReducedMotion();
  const [initialStock,setInitialStock]=useState(true);
  const [tracksStock,setTracksStock]=useState(true);
  const [costMode,setCostMode]=useState<"total"|"unit">("unit");
  const [quantity,setQuantity]=useState("");
  const [buyPrice,setBuyPrice]=useState("");
  const [sellPrice,setSellPrice]=useState("");
  const [bagMode,setBagMode]=useState(false);
  const [bagWeight,setBagWeight]=useState("");
  const [action,setAction] = useState<InventoryAction>();
  const [editingProduct,setEditingProduct]=useState<string>();
  const selectedEdit=products.find(p=>p.id===editingProduct);
  const [archiving,setArchiving]=useState<string>();
  const selectedArchive=products.find(p=>p.id===archiving);
  const [preset,setPreset]=useState("");
  const [name,setName]=useState("");
  const [unit,setUnit]=useState("");
  const [sku,setSku]=useState("");
  const [receiptProduct,setReceiptProduct]=useState("");
  const [receiptUnit,setReceiptUnit]=useState("");
  const [updatePrice,setUpdatePrice]=useState(false);
  const chosen=products.find(p=>p.id===receiptProduct);
  const definedUnits=useQuery({queryKey:["units",...scope(session)],queryFn:({signal})=>api<{units:{id:string;name:string;symbol:string}[]}>("units/",undefined,undefined,signal),enabled:action==="receipt" && session.permissions.includes("inventory")});
  const alternatives=definedUnits.data?.units.filter(u=>chosen && u.name!==chosen.unit && standardGroup(chosen.unit).includes(u.name)) ?? [];
  const suggested=presets.find(p=>p.name===preset)?.units ?? [];
  const unitChoices=[...new Set([...suggested,...units])];
  const [tool,setTool]=useState<StockTool>();
  const [search,setSearch] = useState("");
  const [stockFilter,setStockFilter]=useState<"all"|"low"|"empty"|"services">("all");
  const [note,setNote] = useState("");
  const [busy,setBusy] = useState(false);
  const [uncertain,setUncertain] = useState(false);
  const intent = useRef<{path:string; body:object; key:string} | null>(null);
  const lock = useRef(false);
  const allowed = session.permissions.includes("inventory");
  function select(kind:InventoryAction) {setEditingProduct(undefined);setArchiving(undefined);setTool(undefined);setAction(kind);setNote("");setPreset("");setName("");setUnit("");setSku("");setReceiptProduct("");setReceiptUnit("");setUpdatePrice(false);setInitialStock(true);setTracksStock(true);setCostMode("unit");setQuantity("");setBuyPrice("");setSellPrice("");setBagMode(false);setBagWeight("");}
  async function submit(event:FormEvent<HTMLFormElement>) {
    const data=fields(event); if(lock.current) return;
    if(!intent.current) {
    const product=products.find(p=>p.id===data.product_id);
    let path:string, body:object;
    if(action==="product") {
      path="products/";body={sku:data.sku.trim() || `ITEM-${crypto.randomUUID().slice(0,12)}`,name:data.name.trim(),unit:data.unit.trim(),price:data.price,quantity_precision:Number(data.precision),tracks_stock:data.tracks==="on",
        ...(tracksStock && initialStock ? {initial_stock:{kind:data.initial_kind,quantity:data.initial_quantity,purchase_unit_price:data.initial_buy_price,
          ...(bagMode && unit==="kilograms" ? {kilograms_per_bag:data.initial_bag_weight}:{}),
          charges:[{description:"Inbound transport",amount:data.initial_transport},{description:"Loading and handling",amount:data.initial_handling},{description:"Other acquisition costs",amount:data.initial_other}].filter(c=>c.amount && !/^0+([.]0+)?$/.test(c.amount))}}:{})};
    } else if(action==="price") {
      path="prices/";body={product_id:data.product_id,price:data.price,price_version:product?.price_version};
    } else {
      const charges = [
        {description: "Inbound transport", amount: data.transport},
        {description: "Loading and handling", amount: data.handling},
        {description: "Other acquisition costs", amount: data.landed_cost},
      ].filter(charge => charge.amount && !/^0+([.]0+)?$/.test(charge.amount));
      const quantity=data.quantity;
      try {
        if(data.receipt_unit==="bags_kg") {
          if(product?.unit!=="kilograms") throw Error("Bags by weight require a kilogram-based product.");
          if(!/^\d{1,12}$/.test(quantity)) throw Error("Enter a whole number of bags.");
          multiplyQuantity(quantity,data.bag_weight); // preview validation; server recalculates
        }
      } catch(error) {setNote(errorMessage(error));return;}
      path="stock-receipts/";body={product_id:data.product_id,kind:data.kind,quantity,...(costMode==="unit"?{purchase_unit_price:data.purchase_unit_price}:{purchase_cost:data.purchase_cost}),charges,reference:data.reference || "",
        ...(data.receipt_unit && data.receipt_unit!=="bags_kg" ? {unit_id:data.receipt_unit}:{}), ...(data.receipt_unit==="bags_kg" ? {kilograms_per_bag:data.bag_weight}:{}),
        ...(updatePrice ? {new_selling_price:data.new_selling_price,price_version:product?.price_version}:{}),
        ...(data.purchase_discount ? {purchase_discount:data.purchase_discount} : {}), ...(data.purchase_date ? {purchase_date:data.purchase_date} : {})};
    }
    intent.current = {path,body,key:crypto.randomUUID()};
    }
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
  const stockCounts={all:products.length,low:products.filter(p=>p.tracks_stock && p.low_stock && Number(p.available)>0).length,empty:products.filter(p=>p.tracks_stock && Number(p.available)===0).length,services:products.filter(p=>!p.tracks_stock).length};
  const filtered=products.filter(p=>(p.name+" "+p.sku+" "+(p.barcode ?? "")).toLowerCase().includes(search.trim().toLowerCase()) && (stockFilter==="all" || (stockFilter==="low" && p.tracks_stock && p.low_stock && Number(p.available)>0) || (stockFilter==="empty" && p.tracks_stock && Number(p.available)===0) || (stockFilter==="services" && !p.tracks_stock)));
  const tools:StockTool[]=[...(session.permissions.includes("observations") ? ["Stock count" as const]:[]),...(allowed ? ["Receipt history","Catalog settings","Adjustments","Units","Suppliers",...(products.filter(p=>p.tracks_stock).length>=2 ? ["Shared delivery"]:[])] as StockTool[]:[])];
  let estimate="";
  try {
    const base=(action==="product" && bagMode && unit==="kilograms") || (action==="receipt" && receiptUnit==="bags_kg") ? multiplyQuantity(quantity,bagWeight) : quantity;
    if(base && buyPrice && (action==="product" || (costMode==="unit" && (!receiptUnit || receiptUnit==="bags_kg")))) estimate=multiplyQuantity(base,buyPrice);
  } catch { /* Incomplete input: no estimate. The server validates the actual submission. */ }
  let estimatedBase=quantity;
  try {if(action==="product" && bagMode && unit==="kilograms") estimatedBase=multiplyQuantity(quantity,bagWeight);} catch {estimatedBase="";}
  const previewCost=action==="product" && initialStock ? centsPreview(estimatedBase,buyPrice):undefined;
  const previewSales=action==="product" && initialStock ? centsPreview(estimatedBase,sellPrice):undefined;
  const form = allowed && action && <motion.section key={action} className="panel ol-stock-form ol-r6-form" initial={reducedMotion ? false : {opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{duration:reducedMotion ? 0 : .18}}><div className="ol-r6-form-heading"><div><span className="ol-dash-kicker">INVENTORY</span><h2>{action==="product" ? "Add product and stock" : action==="receipt" ? "Receive stock" : "Change selling price"}</h2><p>Enter the real quantities and prices. We handle the calculations.</p></div>{!uncertain && <button type="button" className="secondary" disabled={busy} onClick={()=>setAction(undefined)}><ArrowLeft size={16}/>Back to inventory</button>}</div>
      <form key={action} onSubmit={submit}><fieldset disabled={busy || uncertain}>
        {action==="product" ? <><div className="ol-form-hint"><strong>1. Choose a common product or add your own</strong><p>Pick a product to fill in its name and recommended measurement. You can edit any suggestion.</p></div>
          <label>Common product<select value={preset} onChange={e=>{const picked=presets.find(p=>p.name===e.target.value);setPreset(e.target.value);setQuantity("");setBagWeight("");if(picked){setName(picked.name);setUnit(picked.units[0]);setBagMode(picked.units[0]==="kilograms" && picked.units.includes("bags"));setTracksStock(picked.group!=="Services");setInitialStock(picked.group!=="Services");setSku(picked.name.toUpperCase().replace(/[^A-Z0-9]+/g,"-")+"-"+crypto.randomUUID().slice(0,8));}}}><option value="">Choose a product or enter your own</option>{presets.map(p=><option key={p.name} value={p.name}>{p.name} · {p.group}</option>)}</select></label>
          <label>Product name<input name="name" required maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></label>
          <label>Unit<input name="unit" required placeholder="Choose or type a unit" maxLength={40} list="ol-stock-units" value={unit} onChange={e=>{setUnit(e.target.value);setBagMode(false);setQuantity("");setBagWeight("");}}/></label><datalist id="ol-stock-units">{unitChoices.map(u=><option key={u} value={u}/>)}</datalist>
          <div className="ol-unit-picks" aria-label="Suggested measurement units">{(suggested.length?suggested:["pieces","litres","kilograms","bags","boxes"]).map(u=><button type="button" className="secondary" aria-pressed={u==="bags" && suggested[0]==="kilograms" ? bagMode : unit===u && !bagMode} key={u} onClick={()=>{setQuantity("");setBagWeight("");setUnit(u==="bags" && suggested[0]==="kilograms" ? "kilograms" : u);setBagMode(u==="bags" && suggested[0]==="kilograms");}}>{u}</button>)}</div>
          <details><summary>Advanced product settings</summary><label>SKU<input name="sku" maxLength={64} value={sku} onChange={e=>setSku(e.target.value)} placeholder="Generated automatically if blank"/></label><label>Quantity decimal places<input name="precision" defaultValue="3" type="number" min={0} max={6} required/></label><label className="checkbox"><input type="checkbox" name="tracks" checked={tracksStock} onChange={e=>{setTracksStock(e.target.checked);setInitialStock(e.target.checked);}}/>Track stock</label>{tracksStock && <label className="checkbox"><input type="checkbox" checked={!initialStock} onChange={e=>setInitialStock(!e.target.checked)}/>Create without stock (advanced)</label>}</details></> :
          <label>Product<select name="product_id" required value={receiptProduct} onChange={e=>{setReceiptProduct(e.target.value);setReceiptUnit("");setUpdatePrice(false);setQuantity("");setBuyPrice("");setBagWeight("");}}><option value="">Choose a product</option>{products.filter(p=>action==="price" || p.tracks_stock).map(p=><option key={p.id} value={p.id}>{p.name} · {p.sku} ({p.unit})</option>)}</select></label>}
        {action!=="receipt" ? <><p className="ol-help">Prices are recorded in {session.business.currency}.</p>{action==="product" && tracksStock && initialStock && <div className="ol-opening-fields"><h3>2. How much stock do you have?</h3><label>Stock type<select name="initial_kind"><option value="purchase">New purchase</option><option value="opening">Opening stock already owned</option></select></label>{unit==="kilograms" && <label>Measure stock in<select value={bagMode?"bags":"kg"} onChange={e=>{setBagMode(e.target.value==="bags");setQuantity("");}}><option value="kg">Kilograms (kg)</option><option value="bags">Bags (enter weight per bag)</option></select></label>}<div className="grid grid-cols-1 gap-3 sm:grid-cols-2"><label>{bagMode && unit==="kilograms" ? "Number of bags" : `Initial quantity (${unit || "units"})`}<input name="initial_quantity" required inputMode={bagMode && unit==="kilograms" ? "numeric":"decimal"} value={quantity} onChange={e=>setQuantity(e.target.value)} placeholder={bagMode && unit==="kilograms" ? "e.g. 100":"e.g. 100000"}/></label>{bagMode && unit==="kilograms" && <label>Kilograms per bag<input name="initial_bag_weight" required inputMode="decimal" value={bagWeight} onChange={e=>setBagWeight(e.target.value)} placeholder="e.g. 50"/></label>}</div>{bagMode && unit==="kilograms" && <p className="ol-help">Total weight: {weightPreview(quantity,bagWeight)} kg</p>}<h3><LockKeyhole size={17}/> 3. Buying price (private)</h3><label>Buying price per {unit || "unit"} ({session.business.currency})<input name="initial_buy_price" required inputMode="decimal" value={buyPrice} onChange={e=>setBuyPrice(e.target.value)} placeholder="e.g. 150"/></label>{estimate && <div className="ol-stock-estimate" role="status"><small>Estimated purchase total before extra costs</small><strong>{session.business.currency} {decimalText(estimate)}</strong></div>}<details><summary>Additional buying costs (optional)</summary><label>Transport<input name="initial_transport" inputMode="decimal"/></label><label>Handling<input name="initial_handling" inputMode="decimal"/></label><label>Other acquisition costs<input name="initial_other" inputMode="decimal"/></label></details></div>}<div className="ol-r6-selling"><h3>{action==="product" && initialStock && tracksStock ? "4. Selling price" : "Selling price"}</h3><p>Per {unit || chosen?.unit || "unit"} · {session.business.currency}. Employees can see this price.</p><label>Selling price<input name="price" required inputMode="decimal" value={sellPrice} onChange={e=>setSellPrice(e.target.value)} placeholder="e.g. 180"/></label></div>{previewCost!==undefined && previewSales!==undefined && <div className="ol-stock-estimate"><small>Potential sales value</small><strong>{money(amountFromCents(previewSales),session.business.currency)}</strong><small>Potential gross profit (private)</small><strong>{money(amountFromCents(previewSales-previewCost),session.business.currency)}</strong><small>Before extra buying costs, expenses and tax.</small></div>}</> :
          <><label>Receipt type<select name="kind"><option value="purchase">Purchase</option><option value="opening">Opening stock</option></select></label>{chosen && <><label>Receive stock in<select name="receipt_unit" value={receiptUnit} onChange={e=>{setReceiptUnit(e.target.value);setQuantity("");setBagWeight("");}}><option value="">{chosen.unit} (base unit)</option>{alternatives.map(u=><option key={u.id} value={u.id}>{u.name} ({u.symbol})</option>)}{chosen.unit==="kilograms" && <option value="bags_kg">Bags — specify kilograms per bag</option>}</select></label>{definedUnits.isError && <p className="ol-help">Additional units are unavailable. You can still use the base unit.</p>}{receiptUnit==="bags_kg" && <label>Kilograms per bag<input name="bag_weight" required inputMode="decimal" value={bagWeight} onChange={e=>setBagWeight(e.target.value)} placeholder="e.g. 50"/></label>}<p className="ol-help">Stock is stored in {chosen.unit}. {receiptUnit==="bags_kg" ? "Enter the actual weight of each equally sized bag; use separate receipts for different bag sizes.":"The server validates configured unit conversions."}</p></>}
          <label>{receiptUnit==="bags_kg" ? "Number of bags" : "Quantity"}<input name="quantity" required inputMode="decimal" value={quantity} onChange={e=>setQuantity(e.target.value)} placeholder="e.g. 100000"/></label>{receiptUnit==="bags_kg" && <p className="ol-help">Total weight: {weightPreview(quantity,bagWeight)} kg</p>}{chosen && <div className="ol-r6-selling"><small>Current selling price / {chosen.unit} (visible to employees)</small><strong>{money(chosen.price,session.business.currency)}</strong><label className="checkbox"><input type="checkbox" checked={updatePrice} onChange={e=>setUpdatePrice(e.target.checked)}/>Update selling price with this delivery</label>{updatePrice && <label>New selling price per {chosen.unit}<input name="new_selling_price" required inputMode="decimal" defaultValue={decimalText(chosen.price)}/></label>}</div>}
          <label>How was the buying cost quoted?<select value={costMode} onChange={e=>setCostMode(e.target.value==="unit"?"unit":"total")}><option value="total">Total purchase cost</option><option value="unit">Buying price per base unit</option></select></label>{costMode==="unit" ? <label>Buying price per {chosen?.unit ?? "base unit"} ({session.business.currency})<input name="purchase_unit_price" required inputMode="decimal" value={buyPrice} onChange={e=>setBuyPrice(e.target.value)}/></label> : <label>Total purchase cost<input name="purchase_cost" required inputMode="decimal"/></label>}
          {estimate && <div className="ol-stock-estimate" role="status"><small>Estimated purchase total before discounts and extra costs</small><strong>{session.business.currency} {decimalText(estimate)}</strong></div>}<details><summary>Additional purchase details (optional)</summary><label>Supplier discount on this purchase<input name="purchase_discount" inputMode="decimal"/></label>
          <label>Purchase date<input name="purchase_date" type="date"/></label>
          <fieldset><legend>Acquisition costs</legend><label>Inbound transport<input name="transport" inputMode="decimal"/></label>
          <label>Loading and handling<input name="handling" inputMode="decimal"/></label>
          <label>Other qualifying costs<input name="landed_cost" inputMode="decimal"/></label></fieldset>
          <label>Reference<input name="reference" maxLength={100}/></label></details></>}
      </fieldset><div className="actions"><button disabled={busy}>{uncertain ? "Retry same submission" : action==="product" ? (tracksStock && initialStock ? "Save product and stock" : "Create product") : action==="receipt" ? "Record receipt" : "Save price"}</button>
        {!uncertain && <button type="button" className="secondary" disabled={busy} onClick={()=>setAction(undefined)}>Cancel</button>}</div></form></motion.section>;
  return <><motion.section className="ol-inventory-banner" initial={reducedMotion ? false : {opacity:0,y:5}} animate={{opacity:1,y:0}} transition={{duration:reducedMotion ? 0 : .18}}><div><span className="ol-dash-kicker">STOCK MADE SIMPLE · R6</span><h2>{allowed ? "Manage your stock" : "Check stock and selling prices"}</h2><p>{allowed ? "Add products, receive deliveries and set prices. We calculate stock balances for you." : "Find an item, check how much is available, and use Record sale to enter a sale."}</p></div><Package size={36} aria-hidden="true"/></motion.section>{note && <p className="notice" role="status">{note}</p>}{form}{!action && <><section className="panel"><div className="panel-heading"><h2>Active products</h2>{allowed && <div className="actions">
    <button disabled={busy || uncertain || Boolean(editingProduct || archiving)} onClick={()=>select("product")}><Plus size={15}/>Add product</button>
    <button disabled={busy || uncertain || Boolean(editingProduct || archiving) || !products.some(p=>p.tracks_stock)} className="secondary" onClick={()=>select("receipt")}>Receive stock</button>
    <button disabled={busy || uncertain || Boolean(editingProduct || archiving) || !products.length} className="secondary" onClick={()=>select("price")}>Change price</button></div>}</div>
    <div className="ol-stock-filters" aria-label="Stock filters">{([ ["all","All products"], ["low","Low stock"], ["empty","Out of stock"], ["services","Services"] ] as const).map(([key,label])=><button key={key} className="secondary" aria-pressed={stockFilter===key} onClick={()=>setStockFilter(key)}>{label}<strong>{stockCounts[key]}</strong></button>)}</div>
    <label className="search"><Search size={17}/><input type="search" aria-label="Search products" placeholder="Search name, SKU or barcode" value={search} onChange={e=>setSearch(e.target.value)}/></label>
    {filtered.length ? <div className="ol-product-grid grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">{filtered.map(p=><article key={p.id} className="ol-product-card"><div className="ol-product-top"><span className="ol-product-icon"><Package size={22}/></span><div><strong>{p.name}</strong><small>{p.sku} · {p.unit}</small></div></div><div className="ol-product-values"><div><small>Available stock</small><strong>{p.tracks_stock ? decimalText(p.available ?? "0") : "Service"}</strong>{p.tracks_stock && <small>{p.unit}</small>}</div><div><small>Selling price / {p.unit}</small><strong>{money(p.price,session.business.currency)}</strong></div></div>{p.tracks_stock && <p className={Number(p.available)===0 ? "ol-stock-empty" : p.low_stock ? "ol-stock-low" : "ol-stock-good"}>{Number(p.available)===0 ? "Out of stock" : p.low_stock ? "Low stock" : "In stock"}</p>}{allowed && <><div className="ol-private-cost"><small>Average stock cost / {p.unit} · private</small><strong>{p.average_unit_cost == null ? "No stock cost yet" : `${session.business.currency} ${decimalText(p.average_unit_cost)}`}</strong><small>Includes allocated buying and acquisition costs.</small></div><div className="ol-row-actions"><button type="button" className="secondary" disabled={busy || uncertain || Boolean(editingProduct || archiving)} onClick={()=>{select("price");setAction(undefined);setEditingProduct(p.id);}}><Pencil size={15}/>Edit</button>{p.tracks_stock && <button type="button" className="secondary" disabled={busy || uncertain || Boolean(editingProduct || archiving)} onClick={()=>{select("receipt");setReceiptProduct(p.id);}}>Add stock</button>}<button type="button" className="secondary" disabled={busy || uncertain || Boolean(editingProduct || archiving)} onClick={()=>{select("price");setReceiptProduct(p.id);}}>Price</button><button type="button" className="secondary ol-archive-action" disabled={busy || uncertain || Boolean(editingProduct || archiving)} onClick={()=>{select("price");setAction(undefined);setArchiving(p.id);}}><Archive size={15}/>Remove</button></div></>}</article>)}</div> : <div className="empty"><Package/><p>{search || stockFilter!=="all" ? "No matching products." : "No active products yet."}</p></div>}
    </section>{allowed && selectedEdit && <section className="panel ol-product-editor" aria-label="Edit product"><h2>Edit {selectedEdit.name}</h2><p>Change the product details. Posted sales and stock history stay intact.</p><CommandForm key={selectedEdit.id} endpoint="catalog/update/" label="Save changes" build={f=>({product_id:selectedEdit.id,name:f.name,barcode:f.barcode,...(selectedEdit.tracks_stock?{reorder_threshold:f.threshold || null}:{})})} onSaved={()=>{setEditingProduct(undefined);setNote("Product details updated.");void refresh();}}><label>Product name<input name="name" required maxLength={120} defaultValue={selectedEdit.name}/></label><label>Barcode<input name="barcode" maxLength={64} defaultValue={selectedEdit.barcode ?? ""}/></label>{selectedEdit.tracks_stock && <label>Low stock warning quantity<input name="threshold" inputMode="decimal" defaultValue={selectedEdit.reorder_threshold ?? ""}/></label>}</CommandForm></section>}{allowed && selectedArchive && <section className="panel ol-product-editor" aria-label="Remove product"><h2>Remove {selectedArchive.name} from active stock?</h2><p>Removing archives this item, not its sales or financial records. You can restore it in Catalog settings.</p>{selectedArchive.tracks_stock && Number(selectedArchive.available)!==0 ? <><p role="alert" className="notice">There is still stock. Use a documented stock adjustment, supplier return or sale before removing this item.</p><button className="secondary" onClick={()=>{setArchiving(undefined);setTool("Adjustments");}}>Review stock adjustments</button></> : <CommandForm key={selectedArchive.id} endpoint="catalog/update/" label="Confirm removal" build={()=>({product_id:selectedArchive.id,active:false})} onSaved={()=>{setArchiving(undefined);setNote("Product removed from active inventory. History preserved.");void refresh();}}/>}</section>}{(editingProduct || archiving) && <button className="secondary" onClick={()=>{setEditingProduct(undefined);setArchiving(undefined);}}>Close product panel</button>}{tools.length>0 && <div className="actions">{tools.map(t=><button className="secondary" disabled={uncertain || busy || Boolean(editingProduct || archiving)} aria-pressed={tool===t} key={t} onClick={()=>{setAction(undefined);setTool(t);setNote("");}}>{t}</button>)}</div>}
    {tool && <Suspense fallback={<p>Loading inventory controls…</p>}><StockControls key={tool} tool={tool} session={session} products={products} refresh={refresh}/></Suspense>}
    </>}</>;
}

export function Team({session}: {session:Session}) {
  const [note,setNote]=useState(""), [link,setLink]=useState(""),[busy,setBusy]=useState(false);
  const [inviteRole,setInviteRole]=useState("employee"),[delivery,setDelivery]=useState("copy");
  const [inviteNotice,setInviteNotice]=useState("");
  const [editing,setEditing]=useState<Member>();
  const [removing,setRemoving]=useState<Member>();
  const [teamView,setTeamView]=useState("current"),[teamPage,setTeamPage]=useState(1);
  const [removalReason,setRemovalReason]=useState("Resigned");
  const members=useQuery({queryKey:["members",...scope(session),teamView,teamPage],queryFn:({signal})=>api<{results:Member[];count:number;next_page:number|null}>(`auth/members?view=${teamView}&page=${teamPage}`,undefined,undefined,signal),retry:false});
  const invitations=useQuery({queryKey:["team-invitations",...scope(session)],queryFn:({signal})=>api<{results:{id:number;email:string;role:string;expires_at:string;permissions:string[]}[]}>("auth/team-invitations/list",undefined,undefined,signal),retry:false});
  async function submit(path:string, body:object, onDone?:(r:Record<string,unknown>)=>void) {
    setBusy(true);setNote("");
    try {const r=await api<Record<string,unknown>>(path,body);onDone?.(r);setNote("Confirmed.");await Promise.all([members.refetch(),invitations.refetch()]);}
    catch(error){setNote(errorMessage(error));}finally{setBusy(false);}
  }
  const grants=["inventory","reports","expenses","approve_expenses","reconcile","investigations","employees","corrections","periods","cycles","exports","credit","settings","discounts"];
  const roleLabel=(role:string)=>role==="co_owner" ? "Co-owner" : role==="owner" ? "Original owner" : role==="manager" ? "Administrator" : "Employee";
  const canManage=(m:Member)=>m.status!=="revoked" && m.role!=="owner" && m.id!==session.membership_id && (m.role!=="co_owner" || (session.role==="owner" && !session.co_owner)) && (session.role==="owner" || (session.permissions.includes("employees") && m.role==="employee"));
  return <><div className="dual"><section className="panel"><h2>Invite a team member</h2><p>Choose who can join your business. They will verify their own email and create a password.</p><form onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);setLink("");setInviteNotice("");void submit("auth/team-invitations",{email:d.get("email"),role:inviteRole,delivery,permissions:inviteRole==="manager" ? d.getAll("invite_grant") : []},r=>{setLink(String(r.link));setInviteNotice(r.email_sent ? "Invitation email accepted by the provider. You can also copy the link." : delivery==="email" ? "Email delivery could not be confirmed. Copy the link or issue a new invitation." : "Your private invitation link is ready.");});}}>
    <label>Email<input name="email" type="email" required/></label><label>Role<select name="role" value={inviteRole} onChange={e=>setInviteRole(e.target.value)}><option value="employee">Employee</option>{session.role==="owner" && <option value="manager">Administrator / manager</option>}{session.role==="owner" && !session.co_owner && <option value="co_owner">Co-owner — full business access</option>}</select></label>
    {inviteRole==="co_owner" && <p className="notice">A co-owner can see financial records and manage the business. Only the original owner can appoint or remove co-owners.</p>}
    {inviteRole==="manager" && <fieldset><legend>Administrator access</legend><p>Grant only the functions this person needs.</p><button className="secondary" type="button" onClick={e=>e.currentTarget.form?.querySelectorAll<HTMLInputElement>('input[name="invite_grant"]').forEach(input=>{input.checked=true;})}>Select all admin permissions</button>{grants.map(g=><label className="checkbox" key={g}><input type="checkbox" name="invite_grant" value={g}/>{g.replaceAll("_"," ")}</label>)}</fieldset>}
    <label>How to share<select value={delivery} onChange={e=>setDelivery(e.target.value)}><option value="copy">Create a link to copy</option><option value="email">Send an invitation email</option></select></label><button disabled={busy}>{delivery==="email"?"Send invitation":"Create invitation link"}</button></form>
    {link && <div className="notice"><p>{inviteNotice}</p><label>Private invitation link<input readOnly value={link} onFocus={e=>e.currentTarget.select()}/></label><button className="secondary" type="button" onClick={()=>{if(!navigator.clipboard){setInviteNotice("Select the link and copy it manually.");return;}void navigator.clipboard.writeText(link).then(()=>setInviteNotice("Link copied. Share it privately.")).catch(()=>setInviteNotice("Select the link and copy it manually."));}}>Copy invitation link</button><p>Expires after 48 hours. The recipient must verify the invited email.</p></div>}</section>
    <section className="panel"><h2>Confirm your identity</h2><p>Privileged changes require recent authentication.</p><form onSubmit={e=>{const form=e.currentTarget,d=fields(e);void submit("auth/reauth",{password:d.password,...(session.local_password_only ? {} : {code:d.code})},()=>form.reset());}}>
    <label>Password<input name="password" type="password" required autoComplete="current-password"/></label>{!session.local_password_only && <label>Authentication code<input name="code" required autoComplete="one-time-code"/></label>}<button disabled={busy} className="secondary">Confirm identity</button></form></section></div>
    {note && <p className="notice" role="status">{note}</p>}<section className="panel"><h2>Pending invitations</h2>{invitations.isError ? <p role="alert">{errorMessage(invitations.error)}</p> : invitations.isPending ? <p>Loading invitations…</p> : invitations.data?.results.length ? <ul className="record-list">{invitations.data.results.map(i=><li key={i.id}><div><strong>{i.email}</strong><small>{roleLabel(i.role)} · expires {new Date(i.expires_at).toLocaleString()}</small></div><button type="button" disabled={busy} className="secondary" onClick={()=>{if(window.confirm("Revoke this invitation? The link will stop working.")){setLink("");void submit("auth/team-invitations/"+i.id+"/revoke",{});}}}>Revoke invitation</button></li>)}</ul> : <p className="empty">No active invitations.</p>}</section><section className="panel"><h2>Team members</h2><div className="actions"><button type="button" className="secondary" aria-pressed={teamView==="current"} onClick={()=>{setTeamView("current");setTeamPage(1);setEditing(undefined);setRemoving(undefined);}}>Current team</button><button type="button" className="secondary" aria-pressed={teamView==="former"} onClick={()=>{setTeamView("former");setTeamPage(1);setEditing(undefined);setRemoving(undefined);}}>Former team members</button></div><p>Remove access when someone leaves. Their historical sales and financial records are retained.</p>{members.isError ? <p role="alert">{errorMessage(members.error)}</p> : <ul className="record-list">{members.data?.results.map(m=><li key={m.id}><div><strong>{m.name || m.email}</strong><small>{m.email} · {roleLabel(m.role)} · {m.status==="revoked" ? "Removed" : m.status}</small></div>
    {canManage(m) && <div className="actions"><button type="button" className="secondary" disabled={busy} onClick={()=>{setRemoving(undefined);setEditing(m);}}>Review</button><button type="button" className="secondary" disabled={busy} onClick={()=>{setEditing(undefined);setRemovalReason("Resigned");setRemoving(m);}}>Remove access</button></div>}</li>)}</ul>}{!members.isPending && !members.isError && !members.data?.results.length && <p className="empty">No members in this list.</p>}<div className="actions"><button type="button" className="secondary" disabled={busy || teamPage===1} onClick={()=>setTeamPage(p=>p-1)}>Previous page</button><button type="button" className="secondary" disabled={busy || !members.data?.next_page} onClick={()=>setTeamPage(p=>p+1)}>Next page</button></div></section>
    {removing && <section className="panel narrow" aria-label="Confirm removal"><h2>Remove {removing.name || removing.email}?</h2><p>This permanently removes access to this business. Existing sales, expenses and audit history are kept. For temporary absence, use Review and suspend the account instead.</p><form onSubmit={e=>{e.preventDefault();void submit("auth/members/"+removing.id,{status:"revoked",reason:removalReason},()=>setRemoving(undefined));}}><label>Reason for removal<select value={removalReason} onChange={e=>setRemovalReason(e.target.value)}>{["Resigned","Employment ended","Contract ended","Access no longer needed","Other"].map(reason=><option key={reason}>{reason}</option>)}</select></label><div className="actions"><button disabled={busy}>Confirm remove access</button><button type="button" className="secondary" disabled={busy} onClick={()=>setRemoving(undefined)}>Cancel</button></div></form></section>}
    {editing && <section className="panel narrow"><h2>Review {editing.name || editing.email}</h2><form key={editing.id} onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);void submit("auth/members/"+editing.id,{status:d.get("status"),...(editing.role==="manager" ? {permissions:d.getAll("grant")} : {})},()=>setEditing(undefined));}}>
      <label>Account status<select name="status" defaultValue={editing.status}>{(({pending:["pending","approved","rejected"],approved:["approved","suspended"],suspended:["suspended","approved"],rejected:["rejected","pending"]} as Record<string,string[]>)[editing.status] ?? [editing.status]).map(s=><option key={s}>{s}</option>)}</select></label>
      {editing.role==="manager" && <fieldset><legend>Admin permissions</legend><p>Choose exactly what this administrator can manage. Full access includes financial reports, inventory and corrections.</p><button type="button" className="secondary" onClick={e=>e.currentTarget.form?.querySelectorAll<HTMLInputElement>('input[name="grant"]').forEach(input=>{input.checked=true;})}>Select all admin permissions</button>{grants.map(g=><label className="checkbox" key={g}><input type="checkbox" name="grant" value={g} defaultChecked={editing.permissions.includes(g)}/>{g.replace("_"," ")}</label>)}</fieldset>}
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
    if(kind==="sales") rows=(query.data.sales ?? []).map(s=><details key={s.id}><summary><div><strong>{money(s.total,s.currency)}{s.voided ? " · Voided" : ""}</strong><small>{s.business_date} · {s.id}</small></div></summary><Receipt sale={s} business={session.business.name} hasLogo={session.business.has_logo}/>{session.permissions.includes("reports") && s.original_gross_profit != null && !s.voided && <div className="ol-private-cost"><small>Original gross profit on this sale · private</small><strong>{money(s.original_gross_profit,s.currency)}</strong><small>Before later returns or corrections and operating expenses. See reports for adjusted period profit.</small></div>}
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
