import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function SalesChart({points}: {points:{index:number;value:number;time:string;amount:string}[]}) {
  return (<ResponsiveContainer width="100%" height="100%" minWidth={0}><AreaChart data={points} margin={{left:0,right:8,top:8,bottom:0}}><defs><linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#2563eb" stopOpacity={0.3}/><stop offset="100%" stopColor="#2563eb" stopOpacity={0.015}/></linearGradient></defs>
      <CartesianGrid strokeDasharray="4 4" vertical={false} stroke="var(--line)"/><XAxis dataKey="time" minTickGap={28} tick={{fill:"var(--dim)",fontSize:11}}/><YAxis width={55} tick={{fill:"var(--dim)",fontSize:11}}/><Tooltip content={({active,payload})=>active && payload?.length ? <span className="chart-tip">{payload[0].payload.time} · {payload[0].payload.amount}</span> : null}/>
      <Area type="linear" dataKey="value" stroke="#2563eb" fill="url(#salesFill)" strokeWidth={3} dot={points.length===1} isAnimationActive={false}/></AreaChart></ResponsiveContainer>);
}
