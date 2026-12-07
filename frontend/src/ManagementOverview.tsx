import { motion, useReducedMotion } from "motion/react";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorMessage, money, scope, type Session } from "./api";
import { ReportPeriod } from "./ReportPeriod";

type Management = {
  gross_sales: string; inventory_value: string; customer_receivables: string;
  supplier_payables: string; total_payables: string; employee_reimbursements: string;
  pending_claims?: number; unresolved_investigations?: number; upcoming_obligations?: number;
  collections?: {expected: string; verified: string; variance: string};
  last_cash_count?: {variance: string; account__name: string; business_date: string} | null;
};
type Summary = {profit_loss: Record<string, string | null>; management: Management; insights: {
  fixed: string; variable: string; inventory: {below_threshold: boolean}[];
}};
type Figure = {label: string; value: string; href: string};

function Figures({title, rows}: {title: string; rows: Figure[]}) {
  return <section className="panel"><h3>{title}</h3><dl className="report-figures">
    {rows.map(row => <div key={row.label}><dt>{row.label}</dt><dd><Link to={row.href} aria-label={row.label + " details"}>
      {row.value}
    </Link></dd></div>)}
  </dl></section>;
}

export default function ManagementOverview({session, day}: {session: Session; day: string}) {
  const reducedMotion=useReducedMotion();
  const [start, setStart] = useState(day);
  const [end, setEnd] = useState(day);
  const valid = Boolean(start && end && start <= end);
  const search = new URLSearchParams({start, end}).toString();
  const report = (register: string) => "/reports?" + search + "&register=" + register;
  const query = useQuery({
    queryKey: ["reports", ...scope(session), day, "summary", start, end],
    queryFn: ({signal}) => api<Summary>("reports/?" + search, undefined, undefined, signal),
    enabled: valid, refetchInterval: 5000, refetchIntervalInBackground: false,
  });
  const currency = session.business.currency;
  const financial = query.data;
  const figures = (label: string, value: string | null, register: string): Figure => ({
    label, value: value === null ? "Unavailable" : money(value, currency), href: report(register),
  });
  const m = financial?.management;
  const pnl = financial?.profit_loss;
  const chart = pnl ? [
    ["Net revenue", pnl.net_revenue], ["Cost of sales", pnl.cogs],
    ["Operating expenses", pnl.operating_expenses], ["Operating profit", pnl.operating_profit],
  ].filter(([, value])=>value != null).map(([label, value]) => ({label, display: money(value!, currency), value: Number(value)})) : [];
  const work: Figure[] = [];
  if (m?.pending_claims !== undefined) work.push({label: "Pending claims", value: String(m.pending_claims), href: "/expenses"});
  if (m?.unresolved_investigations !== undefined) work.push({label: "Open investigations", value: String(m.unresolved_investigations), href: "/investigations"});
  if (m?.upcoming_obligations !== undefined) work.push({label: "Supplier invoices due within 30 days", value: String(m.upcoming_obligations), href: "/reports?register=supplier-ageing&end=" + day});

  return <section className="period-overview" aria-label="Management performance"><div className="panel">
    <div className="panel-heading"><h2>Financial performance</h2><p>Calculated automatically from confirmed sales, stock purchases and posted business costs.</p><Link className="inline-link" to={"/reports?" + search}>Open statements</Link></div>
    <ReportPeriod day={day} start={start} end={end} onChange={(from, through) => {setStart(from); setEnd(through);}}/>
    {valid && !query.isError && pnl && <motion.div className="ol-net-profit" initial={reducedMotion ? false : {opacity:0,y:5}} animate={{opacity:1,y:0}} transition={{duration:.2}}><span>NET PROFIT / LOSS · SELECTED PERIOD</span><strong>{pnl.after_tax == null ? "Unavailable" : money(pnl.after_tax,currency)}</strong><p>After posted operating costs, finance expenses and recorded income tax. Not your cash balance.</p><div className="grid grid-cols-1 gap-2 sm:grid-cols-3"><span>Gross profit <b>{pnl.gross_profit == null ? "Unavailable" : money(pnl.gross_profit,currency)}</b></span><span>Finance costs <b>{pnl.finance_expense == null ? "Unavailable" : money(pnl.finance_expense,currency)}</b></span><span>Recorded tax <b>{pnl.tax_expense == null ? "Unavailable" : money(pnl.tax_expense,currency)}</b></span></div><Link to={report("profit-loss")}>View profit and loss statement</Link><small>Figures are only as complete as your posted records. Review missing expenses and tax before closing the period.</small></motion.div>}
    {valid && !query.isError && pnl && <div className="ol-financial-summary" aria-label="Selected period totals">{[{label:"Sales after discounts",value:pnl.net_revenue,detail:"Money earned from sales",tone:"blue"},{label:"Cost of items sold",value:pnl.cogs,detail:"Buying and acquisition costs",tone:"amber"},{label:"Operating costs",value:pnl.operating_expenses,detail:"Costs of running the business",tone:"violet"},{label:"Operating profit or loss",value:pnl.operating_profit,detail:"Before applicable finance costs and tax",tone:pnl.operating_profit?.startsWith("-") ? "ol-loss":"green"}].map(item=><div key={item.label} className={"ol-financial-total "+item.tone}><span>{item.label}</span><strong>{item.value == null ? "Unavailable" : money(item.value,currency)}</strong><small>{item.detail}</small></div>)}</div>}
    {!valid ? <p role="alert">Choose an ordered date range.</p> : query.error ? <p role="alert">{errorMessage(query.error)}</p> :
      !financial ? <p role="status">Loading posted figures…</p> : <div className="financial-chart" aria-label={"Posted performance in " + currency}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0}><BarChart data={chart} layout="vertical" margin={{left: 0, right: 16}}>
          <CartesianGrid stroke="var(--line)" horizontal={false}/><XAxis type="number" tick={{fill:"var(--dim)",fontSize:11}}/>
          <YAxis type="category" dataKey="label" width={122} tick={{fill:"var(--dim)",fontSize:12}}/>
          <Tooltip content={({active, payload}) => active && payload?.length ? <span className="chart-tip">{payload[0].payload.label} · {payload[0].payload.display}</span> : null}/>
          <Bar dataKey="value" fill="var(--blue)" radius={3} isAnimationActive={false}/>
        </BarChart></ResponsiveContainer></div>}
  </div>
  {valid && !query.isError && financial && m && pnl && <div className="management-grid">
    <Figures title="Sales and costs" rows={[
      figures("Gross sales", m.gross_sales, "employee-sales"), figures("Net revenue", pnl.net_revenue, "profit-loss"),
      figures("Cost of goods sold", pnl.cogs, "profit-loss"), figures("Fixed operating costs", financial.insights.fixed, "expenses"),
      figures("Variable operating costs", financial.insights.variable, "expenses"),
      figures("Operating expenses", pnl.operating_expenses, "profit-loss"), figures("Operating profit", pnl.operating_profit, "profit-loss"),
    ]}/>
    <Figures title={"Balances at " + end} rows={[
      figures("Stock valuation", m.inventory_value, "valuation"), figures("Customer receivables", m.customer_receivables, "receivable-ageing"),
      figures("Supplier invoices outstanding", m.supplier_payables, "supplier-ageing"),
      figures("Total business payables", m.total_payables, "payables"), figures("Employee reimbursements owed", m.employee_reimbursements, "payables"),
      {label: "Products at reorder level", value: String(financial.insights.inventory.filter(p => p.below_threshold).length), href: "/reports?" + search},
      {label: "Buying and landed unit costs", value: "View receipts", href: report("purchase-prices")},
    ]}/>
    {m.collections && <Figures title="Collections" rows={[
      ...([["Expected collections", m.collections.expected], ["Verified collections", m.collections.verified],
        ["Collection variance", m.collections.variance]]).map(([label, value]) => ({label, value: money(value, currency), href: "/reconciliation?" + search})),
      {label: m.last_cash_count ? "Latest cash variance · " + m.last_cash_count.account__name : "Latest cash variance",
        value: m.last_cash_count ? money(m.last_cash_count.variance, currency) : "No count in period", href: report("cash-counts")},
    ]}/>}
    {work.length > 0 && <Figures title="Current work" rows={work}/>}
  </div>}
  </section>;
}
