import { useRef, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Printer } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { ReportPeriod } from './ReportPeriod'
import { api, ApiError, errorMessage, money, scope, type Session, type Product } from './api'

type Line={code:string;name:string;category:string;debit:string;credit:string;balance:string}
type Trend={current:string;previous:string;change:string;percent:string|null}
type Signal={sample_size:number;threshold:string|null;records:{id:string;total?:string;amount?:string;description?:string;business_date?:string}[]}
type Insights={revenue_trend:Trend;profit_trend:Trend;break_even_revenue:string|null;break_even_basis:string;inventory_basis:string;review_basis:string;fixed:string;variable:string;unclassified_costs:string;inventory:{product:string;unit:string;available:string;below_threshold:boolean;days_remaining:string|null}[];large_sales:Signal;unusual_expenses:Signal}
type Summary={basis:string;profit_loss:Record<string,string|null>;balance_sheet:Record<string,string>;trial_balance:Line[];cash_movements:Line[];registers:string[];generated_at:string;insights:Insights}

function InsightPanel({data,currency}:{data:Insights;currency:string}) {
  const trends: [string,Trend][]=[['Net revenue',data.revenue_trend],['Gross profit',data.profit_trend]]
  const signals: [string,Signal][]=[['Large sales',data.large_sales],['Unusual expenses',data.unusual_expenses]]
  return <section className="panel"><h2>Performance indicators</h2>
    <table><caption>Compared with the preceding period of equal length</caption><thead><tr><th>Measure</th><th>Current</th><th>Previous</th><th>Change</th></tr></thead>
      <tbody>{trends.map(([label,t])=><tr key={label}><th>{label}</th><td>{money(t.current,currency)}</td><td>{money(t.previous,currency)}</td><td>{money(t.change,currency)}{t.percent!==null && ' ('+t.percent+'%)'}</td></tr>)}</tbody></table>
    <h3>Break-even revenue</h3><p>{data.break_even_revenue===null?'Insufficient classified cost or sales data':money(data.break_even_revenue,currency)}</p>
    <p>{data.break_even_basis}</p><p>Fixed costs {money(data.fixed,currency)} · Variable costs {money(data.variable,currency)} · Unclassified {money(data.unclassified_costs,currency)}</p>
    <h3>Stock outlook</h3><p>{data.inventory_basis}</p>{!data.inventory.length && <p>No recorded stock movements.</p>}
    <ul className="record-list">{data.inventory.map((p,i)=><li key={i}><span>{p.product} · {p.available} {p.unit}{p.below_threshold?' · Reorder level reached':''}</span>
      <strong>{p.days_remaining===null?'Insufficient sales history':p.days_remaining+' days estimated'}</strong></li>)}</ul>
    <h3>Transactions for review</h3><p>{data.review_basis}</p>{signals.map(([label,s])=><div key={label}><h4>{label}</h4>
      <p>{s.threshold===null?'Insufficient history ('+s.sample_size+' prior entries)':s.records.length+' flagged above '+money(s.threshold,currency)}</p>
      {s.records.map(r=><p key={r.id}>{r.description??r.business_date} · {money(r.amount??r.total!,currency)} · {r.id}</p>)}</div>)}</section>
}
type Cycle={id:string;name:string;product:string;start:string;end:string|null;active:boolean;summary:Record<string,string>}
type Period={id:string;start:string;end:string;reason:string;closed:boolean}
const textName=(s:string)=>s.replaceAll('__',' · ').replaceAll('_',' ')

export function Reports({session,day}:{session:Session;day:string}) {
  const cache=useQueryClient()
  const [params] = useSearchParams()
  const dateParam=(name:string)=>/^\d{4}-\d{2}-\d{2}$/.test(params.get(name) ?? '') ? params.get(name)! : day
  const register = params.get('register') ?? ''
  const [start,setStart]=useState(dateParam('start')),[end,setEnd]=useState(dateParam('end'))
  const [kind,setKind]=useState(/^[a-z-]+$/.test(register) ? register : 'sales'),[offset,setOffset]=useState(0)
  const [tab,setTab]=useState(register ? 'Registers' : 'Financial statements'),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false)
  const pending=useRef<{path:string;data:Record<string,unknown>;key:string}|null>(null)
  const valid=!!start && !!end && end>=start
  const q='?start='+start+'&end='+end
  const key=['reports',...scope(session),day]
  const summary=useQuery({queryKey:[...key,'summary',start,end],queryFn:({signal})=>api<Summary>('reports/'+q,undefined,undefined,signal),enabled:valid})
  const records=useQuery({queryKey:[...key,kind,offset,start,end],queryFn:({signal})=>api<{columns:string[];rows:Record<string,string|number|boolean|null>[];next_offset:number|null}>('reports/records/'+kind+'/'+q+'&offset='+offset+'&limit=25',undefined,undefined,signal),enabled:valid && tab==='Registers'})
  const periods=useQuery({queryKey:[...key,'periods',start,end],queryFn:({signal})=>api<{warnings:Record<string,number>;periods:Period[]}>('periods/'+q,undefined,undefined,signal),enabled:valid && tab==='Periods'})
  const cycles=useQuery({queryKey:[...key,'cycles'],queryFn:({signal})=>api<{cycles:Cycle[]}>('cycles/',undefined,undefined,signal),enabled:tab==='Stock cycles'})
  const products=useQuery({queryKey:[...key,'cycle-products'],queryFn:({signal})=>api<{products:Product[]}>('products/',undefined,undefined,signal),enabled:tab==='Stock cycles'})
  const expenses=useQuery({queryKey:[...key,'allocation-costs'],queryFn:({signal})=>api<{expenses:{id:string;description:string;amount:string}[]}>('expenses/',undefined,undefined,signal),enabled:tab==='Stock cycles' && session.permissions.includes('expenses')})
  const tabs=['Financial statements','Registers',...(session.permissions.includes('periods')?['Periods']:[]),...(session.permissions.includes('cycles')?['Stock cycles']:[])]
  const currency=session.business.currency
  async function command(path:string,data:Record<string,unknown>) {
    if(busy) return
    const item=pending.current??{path,data,key:crypto.randomUUID()}
    pending.current=item;setBusy(true)
    try {
      const saved=await api<{id:string}>(item.path,item.data,item.key)
      pending.current=null;setNotice('Confirmed · '+saved.id)
      await cache.invalidateQueries({queryKey:key})
    } catch(e) {
      if(e instanceof ApiError && e.status<500) pending.current=null
      setNotice(errorMessage(e))
    } finally {setBusy(false)}
  }
  function submit(e:FormEvent<HTMLFormElement>,path:string,extra:Record<string,unknown>={}) {
    e.preventDefault()
    const data=Object.fromEntries(new FormData(e.currentTarget))
    void command(path,{...data,...extra})
  }
  const loadError=summary.error || records.error || periods.error || cycles.error || products.error || expenses.error
  return <><section className="panel"><div className="panel-heading"><h2>Management reports</h2><button className="secondary" onClick={()=>window.print()}><Printer size={16}/>Print</button></div>
    <ReportPeriod day={day} start={start} end={end} onChange={(s,t)=>{setStart(s);setEnd(t);setOffset(0)}}/>
    {valid && summary.data && <p className="report-caption">{session.business.name} · {currency} · {start} – {end} · Generated {new Date(summary.data.generated_at).toLocaleString(undefined,{timeZone:session.business.timezone})} ({session.business.timezone})</p>}
    <div className="actions">{tabs.map(t=><button className={t===tab?'':'secondary'} key={t} aria-pressed={t===tab} onClick={()=>setTab(t)}>{t}</button>)}</div></section>
    {!valid && <p role="alert">Choose a valid date range.</p>}{loadError && <p role="alert" className="notice">{errorMessage(loadError)}</p>}
    {notice && <p role="status" className="notice">{notice} {pending.current && <button disabled={busy} onClick={()=>void command(pending.current!.path,pending.current!.data)}>Retry pending request</button>}</p>}
    {tab==='Financial statements' && summary.data && <><div className="overview-grid">{[['Profit and loss',summary.data.profit_loss],['Management balance sheet',summary.data.balance_sheet]].map(([title,values])=><section className="panel" key={String(title)}><h2>{String(title)}</h2><ul className="record-list">{Object.entries(values).map(([name,v])=><li key={name}><span>{textName(name)}</span><strong>{v==null?'Unavailable':name.endsWith('percent')?String(v)+'%':money(String(v),currency)}</strong></li>)}</ul></section>)}</div>
      <InsightPanel data={summary.data.insights} currency={currency}/>
      <section className="panel"><h2>Trial balance at {end}</h2><div className="table-scroll"><table><thead><tr><th>Account</th><th>Debit</th><th>Credit</th></tr></thead><tbody>{summary.data.trial_balance.map(l=><tr key={l.code}><td>{l.name}</td><td>{money(l.debit,currency)}</td><td>{money(l.credit,currency)}</td></tr>)}</tbody></table></div><p>{summary.data.basis}</p></section>
      <section className="panel"><h2>Cash movements</h2>{summary.data.cash_movements.length?summary.data.cash_movements.map(l=><p key={l.code}>{l.name} · In {money(l.debit,currency)} · Out {money(l.credit,currency)}</p>):<p>No verified money movements in this period.</p>}</section></>}
    {tab==='Registers' && <section className="panel"><div className="panel-heading"><label>Register<select value={kind} onChange={e=>{setKind(e.target.value);setOffset(0)}}>{summary.data?.registers.map(k=><option value={k} key={k}>{textName(k.replaceAll('-',' '))}</option>)}</select></label>
      {session.permissions.includes('exports') && valid && <a className="inline-link" href={'/api/v1/reports/records/'+kind+'/'+q+'&format=csv'}><Download size={15}/>Download CSV</a>}</div>
      {records.data && <><div className="table-scroll"><table><thead><tr>{records.data.columns.map(c=><th key={c}>{textName(c)}</th>)}</tr></thead><tbody>{records.data.rows.map((r,i)=><tr key={i}>{records.data.columns.map(c=><td key={c}>{String(r[c]??'—')}</td>)}</tr>)}</tbody></table></div>
      {!records.data.rows.length && <p>No matching records.</p>}<div className="actions"><button disabled={!offset} onClick={()=>setOffset(offset-25)}>Previous</button><button disabled={records.data.next_offset===null} onClick={()=>setOffset(records.data!.next_offset!)}>Next</button></div></>}</section>}
    {tab==='Periods' && periods.data && <section className="panel narrow"><h2>Close financial period</h2>{Object.entries(periods.data.warnings).map(([k,v])=><p key={k}>{textName(k)} · {v}</p>)}
      <form onSubmit={e=>{const override=(e.currentTarget.elements.namedItem('override') as HTMLInputElement).checked;submit(e,'periods/',{start,end,override})}}><label>Closure reason<input required name="reason"/></label><label><input type="checkbox" name="override"/>Authorise override of listed outstanding items</label><button disabled={busy||!valid}>Close period</button></form>
      {periods.data.periods.map(p=><details key={p.id}><summary>{p.start} – {p.end} · {p.closed?'Closed':'Reopened'}</summary><p>{p.reason}</p>{p.closed && <form onSubmit={e=>submit(e,'periods/reopen/',{period_id:p.id})}><label>Reopening reason<input required name="reason"/></label><button disabled={busy}>Reopen period</button></form>}</details>)}</section>}
    {tab==='Stock cycles' && <section className="panel narrow"><h2>Stock cycles</h2><form onSubmit={e=>submit(e,'cycles/')}><label>Cycle name<input required name="name"/></label><label>Product<select required name="product_id">{products.data?.products.filter(p=>p.tracks_stock).map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><button disabled={busy}>Open cycle</button></form>
      {cycles.data?.cycles.map(c=><details key={c.id}><summary>{c.name} · {c.product} · {c.active?'Active':'Closed'}</summary>{Object.entries(c.summary).map(([k,v])=><p key={k}>{textName(k)} · {v}</p>)}
        {c.active && <><form onSubmit={e=>submit(e,'cycles/close/',{cycle_id:c.id})}><label>Closing count notes<input required name="note"/></label><button disabled={busy}>Close cycle</button></form>
        {expenses.data && <form onSubmit={e=>submit(e,'allocations/',{cycle_id:c.id})}><label>Expense<select name="expense_id" required>{expenses.data.expenses.map(x=><option key={x.id} value={x.id}>{x.description} · {money(x.amount,currency)}</option>)}</select></label>
        <label>Allocation method<select name="method">{['calendar_day','usage','sales_value','owner_defined','direct'].map(m=><option key={m} value={m}>{textName(m)}</option>)}</select></label>
        <label>Amount for direct allocation<input name="amount" inputMode="decimal"/></label><label>Share used<input name="numerator" inputMode="decimal"/></label><label>Total basis<input name="denominator" inputMode="decimal"/></label><label>Calculation note<input name="explanation" required/></label><button disabled={busy}>Allocate cost</button></form>}</>}</details>)}</section>}
  </>
}
