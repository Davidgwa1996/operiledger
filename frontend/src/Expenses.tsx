import { useState, type ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, errorMessage, money, scope, type Session } from './api'
import { Amount, CommandForm, Reauth } from './CommandForm'
import { EvidenceUpload } from './Investigations'
import { ExpenseClassification } from './ExpenseClassification'

type Category = {id:string;name:string;treatment:string}
type Claim = {id:string;employee:string;amount:string;description:string;reason:string;incurred:string;source:string;category:string;status:string;approved:string|null;review_note:string;expense_id:string|null;outstanding_reimbursement:string;evidence_ids:string[];own_claim?:boolean;linked_existing?:boolean;replies?:{id:string;message:string;created_at:string}[]}
type Expense = {id:string;description:string;incurred:string;funding:string;amount:string;treatment:string;evidence_ids:string[]}
type Draft = {id:string;template_id:string;due_date:string;review__action?:string|null;review__expense_id?:string|null}
type Template = {id:string;description:string;amount:string}
type Budget = {id:string;category_id:string;budget:string;actual:string;remaining:string}

function Entry({title,path,children,onSaved,extra={}}:{title:string;path:string;children?:ReactNode;onSaved:()=>void;extra?:Record<string,string>}) {
  return <CommandForm endpoint={path} label={title} onSaved={onSaved} build={values=>({
    ...Object.fromEntries(Object.entries(values).filter(([,value])=>value!=="")),...extra,
  })}>{children}</CommandForm>
}

export function Expenses({session,day}:{session:Session;day:string}) {
  const client=useQueryClient()
  const manage=session.permissions.includes('expenses')
  const review=session.permissions.includes('approve_expenses')
  const [tab,setTab]=useState('Claims')
  const [selected,setSelected]=useState<string>()
  const [claimOffset,setClaimOffset]=useState(0),[expenseOffset,setExpenseOffset]=useState(0)
  const key=['expense-workspace',...scope(session),day]
  const refresh=()=>{void client.invalidateQueries({queryKey:key})}
  const categories=useQuery({queryKey:[...key,'categories'],queryFn:({signal})=>api<{categories:Category[]}>('expense-categories/',undefined,undefined,signal)})
  const claims=useQuery({queryKey:[...key,'claims',claimOffset],queryFn:({signal})=>api<{claims:Claim[];next_offset:number|null}>('claims/?limit=25&offset='+claimOffset,undefined,undefined,signal),refetchInterval:5000})
  const entries=useQuery({queryKey:[...key,'entries',expenseOffset],queryFn:({signal})=>api<{expenses:Expense[];next_offset:number|null}>('expenses/?limit=25&offset='+expenseOffset,undefined,undefined,signal),enabled:manage && tab==='Ledger'})
  const budgets=useQuery({queryKey:[...key,'budgets'],queryFn:({signal})=>api<{budgets:Budget[]}>('budgets/',undefined,undefined,signal),enabled:manage && tab==='Budgets'})
  const recurring=useQuery({queryKey:[...key,'recurring'],queryFn:({signal})=>api<{templates:Template[];drafts:Draft[]}>('recurring/',undefined,undefined,signal),enabled:manage && tab==='Recurring'})
  const list=categories.data?.categories ?? []
  const categorySelect=<label>Category<select name="category_id" required defaultValue=""><option value="" disabled>Choose category</option>{list.filter(c=>c.treatment!=='inventory_acquisition').map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
  const dateField=<label>Date incurred<input required type="date" name="incurred" defaultValue={day} max={day}/></label>
  const description=<label>Description<input required name="description" maxLength={350}/></label>
  const accountOptions=<><option value="cash">Cash</option><option value="bank">Bank</option><option value="mobile_money">Mobile money</option></>
  const claim=claims.data?.claims.find(c=>c.id===selected)
  const own=claim?.own_claim ?? !review
  const classify=<label>Approved accounting category<select name="category_id" defaultValue=""><option value="">Use claim category</option>{list.filter(c=>c.treatment!=="inventory_acquisition").map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
  const format=(v:string)=>money(v,session.business.currency)
  const problem=categories.error || claims.error || entries.error || budgets.error || recurring.error
  return <><div className="actions">{(manage?['Claims','Ledger','Budgets','Recurring','Categories']:['Claims']).map(v=><button className={tab===v?'':'secondary'} key={v} onClick={()=>setTab(v)} aria-pressed={tab===v}>{v}</button>)}</div>
    {problem && <p role="alert" className="notice">{errorMessage(problem)}</p>}
    {(review || session.permissions.includes("corrections")) && <Reauth/>}
    {tab==='Claims' && <><section className="panel narrow"><h2>Submit expense claim</h2><Entry title="Submit expense" path="claims/" onSaved={refresh}>
      <ExpenseClassification categories={list}/><Amount/>{dateField}<label>Business reason<input required name="reason" maxLength={350}/></label>
      <label>Paid from<select name="source"><option value="employee">My own money</option>{accountOptions}</select></label>
    </Entry></section><section className="panel"><h2>{review?'Claims to review':'My claims'}</h2>
      {!claims.data?.claims.length && <p>No claims in this view.</p>}<ul className="record-list">{claims.data?.claims.map(c=><li key={c.id}>
        <div><strong>{c.description}</strong><small>{c.employee} · {c.category} · {c.status.replaceAll('_',' ')}</small></div>
        <button className="secondary" onClick={()=>setSelected(c.id)}>{format(c.amount)} · Details</button></li>)}</ul>
        <div className="paging"><button className="secondary" disabled={!claimOffset} onClick={()=>setClaimOffset(claimOffset-25)}>Previous</button><button className="secondary" disabled={!claims.data?.next_offset} onClick={()=>setClaimOffset(claims.data!.next_offset!)}>Next</button></div></section>
      {claim && <section className="panel narrow" key={claim.id}><h2>{claim.description}</h2><p>{claim.reason}</p><p>{claim.incurred} · {claim.source} · {format(claim.amount)}</p>
        {claim.review_note && <p>Review · {claim.review_note}</p>}
        {claim.linked_existing && <p>Linked to an existing expense · {claim.expense_id}</p>}
        {claim.replies?.map(r=><p key={r.id}>{r.created_at.slice(0,10)} · {r.message}</p>)}
        {own && claim.status==="more_information" && <Entry title="Reply to reviewer" path="claims/reply/" extra={{claim_id:claim.id}} onSaved={refresh}><label>Additional information<textarea required name="message" maxLength={1000}/></label></Entry>}
        {claim.evidence_ids?.map((id,i)=><p key={id}><a href={'/api/v1/evidence/'+id+'/'}>View receipt {i+1}</a></p>)}
        <EvidenceUpload kind="claim_id" id={claim.id} onSaved={refresh}/>
        {review && !own && ['submitted','under_review','more_information'].includes(claim.status) && <>
          <Entry title="Approve claim" path="claim-decisions/" extra={{claim_id:claim.id,status:'approved',approved:claim.amount}} onSaved={refresh}>{classify}<label>Approval reason<input name="reason" required/></label></Entry>
          <details><summary>Approve and post immediately</summary><CommandForm label="Approve and post" endpoint="claims/approve-and-post/" build={f=>({claim_id:claim.id,status:f.status,approved:f.approved,reason:f.reason,...(f.category_id ? {category_id:f.category_id}:{})})} onSaved={refresh}>
            <label>Decision<select name="status"><option value="approved">Full approval</option><option value="partially_approved">Partial approval</option></select></label><Amount name="approved" label="Approved amount" value={claim.amount}/>{classify}<label>Approval reason<input name="reason" required maxLength={350}/></label></CommandForm></details>
          <details><summary>Other decisions</summary><Entry title="Record decision" path="claim-decisions/" extra={{claim_id:claim.id}} onSaved={refresh}><label>Decision<select name="status"><option value="more_information">Request information</option><option value="under_review">Under review</option><option value="rejected">Reject</option></select></label><label>Review note<input required name="reason"/></label></Entry>
          <Entry title="Partially approve" path="claim-decisions/" extra={{claim_id:claim.id,status:'partially_approved'}} onSaved={refresh}><Amount label="Approved amount" name="approved"/><label>Reason<input required name="reason"/></label></Entry></details></>}
        {review && !own && ['approved','partially_approved'].includes(claim.status) && <><Entry title="Post approved expense" path="expenses/" extra={{claim_id:claim.id}} onSaved={refresh}/>
          <details><summary>Link an existing expense</summary><Entry title="Link approved claim" path="claims/link/" extra={{claim_id:claim.id}} onSaved={refresh}><label>Existing expense identifier<input required name="expense_id"/></label><label>Reason for link<input required name="reason" maxLength={350}/></label></Entry></details></>}
        {review && claim.expense_id && claim.status==='reimbursement_pending' && <Entry title="Record reimbursement" path="reimbursements/" extra={{expense_id:claim.expense_id}} onSaved={refresh}>
          <Amount label="Reimbursement amount" value={claim.outstanding_reimbursement}/><label>Paid from<select name="account">{accountOptions}</select></label><label>Payment reference<input name="reference" required/></label></Entry>}
      </section>}</>}
    {manage && tab==='Ledger' && <><section className="panel narrow"><h2>Record official expense</h2><Entry title="Post expense" path="expenses/" onSaved={refresh}>
      <ExpenseClassification categories={list}/><Amount/>{dateField}<label>Funding<select name="funding"><option value="payable">Unpaid · supplier payable</option>{accountOptions}</select></label>
      <details><summary>Period covered</summary><label>Coverage starts<input type="date" name="period_start"/></label>
        <label>Coverage ends<input type="date" name="period_end"/></label></details>
    </Entry></section><section className="panel"><h2>Posted expenses</h2>{entries.data?.expenses.map(e=><details key={e.id}><summary>{e.description} · {format(e.amount)}</summary><p>{e.incurred} · {e.funding} · {e.treatment}</p><small>{e.id}</small>
      {e.evidence_ids.map((id,i)=><p key={id}><a href={'/api/v1/evidence/'+id+'/'}>View receipt {i+1}</a></p>)}
      <EvidenceUpload kind="expense_id" id={e.id} onSaved={refresh}/>
      {session.permissions.includes("corrections") && <Entry title="Post classification adjustment" path="expenses/reclassify/" extra={{expense_id:e.id}} onSaved={refresh}>{categorySelect}<label>Reason for reclassification<input required name="reason" maxLength={350}/></label></Entry>}</details>)}
      <div className="paging"><button className="secondary" disabled={!expenseOffset} onClick={()=>setExpenseOffset(expenseOffset-25)}>Previous</button><button className="secondary" disabled={!entries.data?.next_offset} onClick={()=>setExpenseOffset(entries.data!.next_offset!)}>Next</button></div></section></>}
    {manage && tab==='Budgets' && <section className="panel narrow"><h2>Monthly budgets</h2><Entry title="Save budget" path="budgets/" onSaved={refresh}>{categorySelect}<Amount label="Budget amount"/><label>First day of month<input type="date" name="month" required defaultValue={day.slice(0,7)+'-01'}/></label></Entry>
      {budgets.data?.budgets.map(b=><p key={b.id}>{list.find(c=>c.id===b.category_id)?.name} · {format(b.actual)} spent of {format(b.budget)} · {format(b.remaining)} remaining</p>)}</section>}
    {manage && tab==='Recurring' && <section className="panel narrow"><h2>Monthly expense reminders</h2><Entry title="Create reminder" path="recurring/" onSaved={refresh}>{categorySelect}{description}<Amount/><label>First due date<input type="date" name="first_date" required defaultValue={day}/></label></Entry>
      {recurring.data?.templates.map(t=><p key={t.id}>{t.description} · {format(t.amount)}</p>)}{recurring.data?.drafts.map(d=><details key={d.id}><summary>Draft due {d.due_date} · {recurring.data?.templates.find(t=>t.id===d.template_id)?.description}</summary>
        {d.review__action ? <p>Reviewed · {d.review__action}{d.review__expense_id ? " · "+d.review__expense_id:""}</p> : <><Entry title="Post reviewed draft" path="recurring/review/" extra={{draft_id:d.id,action:"post"}} onSaved={refresh}><label>Actual funding<select name="funding" required defaultValue=""><option value="">Select funding</option><option value="payable">Unpaid · supplier payable</option>{accountOptions}</select></label><label>Review reason<input required name="reason"/></label></Entry>
        <Entry title="Dismiss draft" path="recurring/review/" extra={{draft_id:d.id,action:"dismiss"}} onSaved={refresh}><label>Dismissal reason<input required name="reason"/></label></Entry></>}</details>)}</section>}
    {manage && tab==='Categories' && <section className="panel narrow"><h2>Expense categories</h2><Entry title="Create category" path="expense-categories/" onSaved={refresh}><label>Name<input required name="name" maxLength={100}/></label>
      <label>Accounting treatment<select name="treatment">{['operating_expense','selling_expense','finance_expense','tax_expense','capital_asset','drawings'].map(t=><option key={t} value={t}>{t.replaceAll('_',' ')}</option>)}</select></label>
      <label>Cost behaviour<select name="behaviour">{['fixed','variable','mixed','one_off'].map(t=><option key={t} value={t}>{t.replace('_',' ')}</option>)}</select></label></Entry></section>}
  </>
}
