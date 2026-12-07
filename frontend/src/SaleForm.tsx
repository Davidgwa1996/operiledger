import { useEffect, useRef, useState, type FormEvent } from "react";
import { motion, useReducedMotion } from "motion/react";
import { ArrowRight, CheckCircle2, Plus, Printer, Trash2 } from "lucide-react";
import { CreditCustomer } from "./Credit";
import { api, ApiError, amountFromCents, centsPreview, decimalText, errorMessage, money, type Product, type Sale, type Session } from "./api";

type ItemInput = { product_id: string; quantity: string; price_version: number; discount?:string };
type PaymentInput = {method: string; amount: string; reference: string};
type Payload = {items: ItemInput[]; payments: PaymentInput[];customer_id?:string};
export type Pending = {key: string; payload?: Payload; reason?: string};
type Props = {
  session: Session; products: Product[]; pending?: Pending; onPending: (v?: Pending) => void;
  onRefresh: () => Promise<void>; online: boolean; replaceSaleId?: string;
};

export function Receipt({sale, business,hasLogo=false}: {sale: Sale; business: string;hasLogo?:boolean}) {
  return <article className="receipt print-area"><span className={sale.voided ? "chip amber" : "chip green"}><CheckCircle2 size={15}/>{sale.voided ? "Voided sale" : "Confirmed sale"}</span>
    {hasLogo && <img className="receipt-logo" src="/api/v1/business/logo/" alt={business+" logo"}/>}<h2>{business}</h2><p>Sales receipt <code>{sale.id}</code></p><p>{sale.business_date} · {sale.currency}</p>
    <ul className="record-list">{sale.items.map(item => <li key={item.product_id}><div><strong>{item.name}</strong><small>{decimalText(item.quantity)} {item.unit} × {money(item.price, sale.currency)}</small>
      {item.discount && !/^0(?:\.0+)?$/.test(item.discount) && <small>Line discount {money(item.discount, sale.currency)}</small>}</div><b>{money(item.total, sale.currency)}</b></li>)}</ul>
    <p className="amount-line">Total <strong>{money(sale.total, sale.currency)}</strong></p>
    <h3>Reported payments</h3>{sale.payments.map((p, i) => <p key={i}>{p.method.replace("_", " ")} · {money(p.amount, sale.currency)} {p.reference}{p.revised_method ? " → Revised: " + p.revised_method.replace("_", " ") + (p.revised_reference ? " " + p.revised_reference : "") : ""}</p>)}
    {sale.credit_at_sale && Number(sale.credit_at_sale)>0 && <p>Credit at sale {money(sale.credit_at_sale,sale.currency)} · Due {sale.credit_due_date}</p>}
    <button className="secondary no-print" onClick={() => window.print()}><Printer size={16}/>Print receipt</button>
  </article>;
}

export function SaleForm({session, products, pending, onPending, onRefresh, online, replaceSaleId}: Props) {
  const reducedMotion=useReducedMotion();
  const [items, setItems] = useState<{product_id:string;quantity:string;discount?:string}[]>([{product_id: products.length === 1 ? products[0].id : "", quantity: ""}]);
  const [payments, setPayments] = useState<PaymentInput[]>([{method: "cash", amount: "", reference: ""}]);
  const [creditMode,setCreditMode]=useState("paid"),[customer,setCustomer]=useState("");
  const [receipt, setReceipt] = useState<Sale>();
  const [reason,setReason]=useState(""),[replacement,setReplacement]=useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const locked = useRef(false);
  const [unknown, setUnknown] = useState(false);
  const {currency, name} = session.business;
  const rows = items.map(item => ({...item, product: products.find(p => p.id === item.product_id)}));
  const cents = rows.map(row => {
    const gross = row.product ? centsPreview(row.quantity, row.product.price) : undefined;
    if (!row.discount) return gross;
    if (gross === undefined || !/^[0-9]{1,18}([.][0-9]{1,2})?$/.test(row.discount)) return;
    const [whole, fraction=""] = row.discount.split(".");
    const discount = BigInt(whole+fraction.padEnd(2,"0"));
    if (discount < gross) return gross-discount;
  });
  const preview = cents.every((c): c is bigint => c !== undefined) ? amountFromCents(cents.reduce((sum,c) => sum+c,0n)) : undefined;
  const reset = () => {
    setItems([{product_id: products.length === 1 ? products[0].id : "", quantity: ""}]);
    setPayments([{method:"cash", amount:"", reference:""}]);
    setCreditMode("paid");setCustomer("");
    setReceipt(undefined); setMessage(""); setUnknown(false);
  };
  useEffect(() => {
    if (products.length === 1) setItems(current => current.length === 1 && !current[0].product_id ? [{...current[0], product_id:products[0].id}] : current);
  }, [products]);
  const complete = (sale: Sale) => {setReceipt(sale); onPending(undefined); setUnknown(false); setMessage(""); void onRefresh();};
  async function perform(intent: Pending, check: boolean) {
    if (locked.current) return;
    locked.current = true; setBusy(true); setMessage("");
    try {
      if (replaceSaleId && intent.payload) {
        const result=await api<{replacement_id:string}>("sale-voids/",{sale_id:replaceSaleId,kind:"wrong_product",
          stock_status:"never_delivered",reason:intent.reason,replacement:intent.payload},intent.key);
        setReplacement(result.replacement_id);onPending(undefined);void onRefresh();return;
      }
      if (check) {
        try { const sale = await api<Sale>("sales/status/" + intent.key + "/"); complete(sale); return; }
        catch (error) {
          if (!(error instanceof ApiError && error.status === 404)) throw error;
          if (!intent.payload) {setUnknown(true); setMessage("No confirmed sale was found in your current access scope. Check the sales list before starting another sale."); return;}
        }
      }
      if (intent.payload) complete(await api<Sale>("sales/", intent.payload, intent.key));
    } catch (error) {
      if (error instanceof ApiError && [400,404,409,415,422].includes(error.status)) {
        onPending(undefined); void onRefresh();
        setMessage(errorMessage(error));
      } else setMessage(errorMessage(error) + " Check status before trying again.");
    } finally {locked.current=false; setBusy(false);}
  }
  function submit(event: FormEvent) {
    event.preventDefault(); if (pending || !online || busy || !preview) return;
    if (new Set(items.map(item => item.product_id)).size !== items.length) {setMessage("Combine repeated products on one line."); return;}
    const payload = {
      items:rows.map(row => ({product_id:row.product_id, quantity:row.quantity, price_version:row.product!.price_version,
        ...(row.discount ? {discount:row.discount} : {})})),
      payments:creditMode==="full_credit" ? [] : payments.map(p => ({...p, amount:payments.length === 1 && creditMode==="paid" ? preview : p.amount})),
      ...(creditMode==="paid" ? {}:{customer_id:customer}),
    };
    const intent = {key:crypto.randomUUID(), payload, ...(replaceSaleId ? {reason} : {})};
    onPending(intent); void perform(intent, false);
  }
  if (replacement) return <p className="notice" role="status">Confirmed replacement sale <code>{replacement}</code></p>;
  if (receipt) return <section className="panel narrow"><Receipt sale={receipt} business={name} hasLogo={session.business.has_logo}/>{session.permissions.includes("reports") && receipt.original_gross_profit != null && !receipt.voided && <div className="ol-private-cost no-print"><small>Original gross profit · private</small><strong>{money(receipt.original_gross_profit,currency)}</strong><small>Before operating expenses and later corrections.</small></div>}<button className="no-print" onClick={reset}>Record another sale<ArrowRight size={16}/></button></section>;
  if (pending) return <section className="panel narrow" aria-live="polite"><h2>{busy ? "Checking submission…" : "Pending submission"}</h2><p>The sale requires confirmation from the server.</p><p>Submission <code>{pending.key}</code></p>{message && <p className="notice">{message}</p>}
    <button disabled={busy || !online} onClick={() => void perform(pending, true)}>{replaceSaleId ? "Retry same correction" : pending.payload ? "Check status and retry" : "Check status"}</button>
    {unknown && !pending.payload && <button className="secondary" onClick={() => {onPending(undefined);reset();}}>I checked my sales. Start a new sale</button>}</section>;
  if (!products.length) return <section className="panel empty"><h2>No active products</h2><p>An authorised inventory user can add a product before sales begin.</p></section>;
  return <motion.form className="panel sale-form narrow ol-r6-sale" onSubmit={submit} initial={reducedMotion ? false : {opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{duration:reducedMotion ? 0 : .18}}>
    <div className="ol-sale-guide" aria-label="How to record a sale"><span><b>1.</b> Choose item</span><span><b>2.</b> Enter quantity</span><span><b>3.</b> Choose payment</span><span><b>4.</b> Confirm</span></div><h2>Sale items</h2>{rows.map((row, i) => <div className="sale-row" key={i}>
      <label>{i === 0 ? "Product" : "Product " + (i+1)}<select required value={row.product_id} onChange={e => setItems(items.map((it,j) => j===i ? {...it,product_id:e.target.value}:it))}>
        <option value="">Choose a product</option>{products.map(p=><option key={p.id} value={p.id}>{p.name} · {p.sku}</option>)}</select></label>
      {row.product && <small>{money(row.product.price, currency)} / {row.product.unit}{row.product.tracks_stock ? " · Available " + decimalText(row.product.available ?? "0") + " " + row.product.unit : " · Service"}</small>}
      <label>{i === 0 ? "Quantity" : "Quantity " + (i+1)}<input required inputMode="decimal" pattern={row.product?.quantity_precision === 0 ? "[0-9]+" : "[0-9]+(\\.[0-9]{1," + (row.product?.quantity_precision ?? 6) + "})?"} value={row.quantity} onChange={e=>setItems(items.map((it,j)=>j===i ? {...it,quantity:e.target.value}:it))}/></label>
      {session.permissions.includes("discounts") && <label>Line discount<input inputMode="decimal" value={row.discount ?? ""} pattern="[0-9]+([.][0-9]{1,2})?" onChange={e=>setItems(items.map((it,j)=>j===i ? {...it,discount:e.target.value}:it))}/></label>}
      {i>0 && <button className="text-button" type="button" onClick={()=>setItems(items.filter((_,j)=>j!==i))}><Trash2 size={15}/>Remove item</button>}</div>)}
    {items.length < Math.min(products.length,100) && <button className="secondary" type="button" onClick={()=>setItems([...items,{product_id:"",quantity:""}])}><Plus size={15}/>Add item</button>}
    <div className="amount-line"><span>Sale preview</span><strong>{preview ? money(preview,currency) : "—"}</strong></div>
    <h2>Reported payment</h2>{!replaceSaleId && <label>Payment terms<select value={creditMode} onChange={e=>setCreditMode(e.target.value)}><option value="paid">Paid in full</option><option value="partial">Part paid on approved credit</option><option value="full_credit">Full sale on approved credit</option></select></label>}
    {creditMode!=="paid" && <CreditCustomer session={session} customer={customer} onChange={setCustomer}/>}
    {creditMode!=="full_credit" && payments.map((payment,i)=><div className="sale-row" key={i}>
      <label>Payment method{payments.length>1 ? " " + (i+1):""}<select value={payment.method} onChange={e=>setPayments(payments.map((p,j)=>i===j ? {...p,method:e.target.value}:p))}>
        <option value="cash">Cash</option><option value="mobile_money">Mobile money</option><option value="bank">Bank transfer</option><option value="card">Card</option></select></label>
      {(payments.length>1 || creditMode==="partial") && <label>Payment amount {i+1}<input required inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" value={payment.amount} onChange={e=>setPayments(payments.map((p,j)=>i===j ? {...p,amount:e.target.value}:p))}/></label>}
      {payment.method!=="cash" && <label>Payment reference<input required maxLength={100} value={payment.reference} onChange={e=>setPayments(payments.map((p,j)=>i===j ? {...p,reference:e.target.value}:p))}/></label>}
      {i>0 && <button className="text-button" type="button" onClick={()=>setPayments(payments.filter((_,j)=>j!==i))}>Remove payment</button>}
    </div>)}
    {creditMode!=="full_credit" && payments.length<20 && <button className="text-button" type="button" onClick={()=>setPayments([...payments,{method:"mobile_money",amount:"",reference:""}])}><Plus size={15}/>Split payment</button>}
    {replaceSaleId && <><label>Reason for replacement<textarea value={reason} onChange={e=>setReason(e.target.value)} required maxLength={240}/></label>
      <label className="checkbox"><input required type="checkbox"/>The original listed items were never delivered.</label></>}
    {message && <p className="notice" role="alert">{message}</p>}
    <button disabled={!online || busy || !preview || preview==="0.00"}>{replaceSaleId ? "Confirm replacement sale" : "Confirm sale"}<ArrowRight size={16}/></button>
  </motion.form>;
}
