import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "motion/react";
import { Activity, ArrowDownUp, ArrowLeft, ArrowRight, Home, Bell, BookOpen, Boxes, Check, CircleDollarSign, ClipboardList, LayoutDashboard, LogOut, Menu, Moon, Plus, Settings, Sun, Users, UserRound, CircleHelp, Wifi, WifiOff } from "lucide-react";
import { api, businessDay, decimalText, errorMessage, localTime, money, scope, type AuthState, type Dashboard, type Product, type Session } from "./api";
import { Auth, Brand } from "./Auth";
import { Welcome } from "./Welcome";
import { DemoEntry } from "./DemoEntry";
import { Inventory, Records, Team } from "./Operations";
import { SaleForm, type Pending } from "./SaleForm";
import "./styles.css";
import "./entry.css";
import "./polish.css";
import "./workspace-modern.css";
import "./workspace-final.css";
import "./workspace-r4.css";
import "./workspace-r5.css";
import { PersonalAccount } from "./PersonalAccount";
import { WorkspaceGuide } from "./WorkspaceGuide";
import { Button } from "./components/ui/button";
import { Authenticator } from "./Authenticator";

const SalesChart = lazy(() => import("./SalesChart"));
const ManagementOverview = lazy(() => import("./ManagementOverview"));
const Expenses = lazy(() => import("./Expenses").then(module => ({default:module.Expenses})));
const Reconciliation = lazy(() => import("./Reconciliation").then(module=>({default:module.Reconciliation})));
const Investigations = lazy(() => import("./Investigations").then(module=>({default:module.Investigations})));
const Reports = lazy(() => import("./Reports").then(module=>({default:module.Reports})));
const BusinessSettings = lazy(() => import("./BusinessSettings"));

const pages = [
  {path:"/",label:"Overview",icon:LayoutDashboard}, {path:"/sale",label:"Record sale",icon:Plus,grant:"sales"},
  {path:"/inventory",label:"Inventory",icon:Boxes}, {path:"/sales",label:"Sales",icon:ClipboardList,grant:"sales"},
  {path:"/expenses",label:"Expenses",icon:CircleDollarSign,grant:"claims"},
  {path:"/reconciliation",label:"Cash & shifts",icon:ArrowDownUp,grant:"shifts"},
  {path:"/investigations",label:"Messages",icon:ClipboardList,grant:"messages"},
  {path:"/reports",label:"Reports",icon:Activity,grant:"reports"},
  {path:"/journal",label:"Journal",icon:BookOpen,grant:"reports"},{path:"/team",label:"Team",icon:Users,grant:"employees"},
  {path:"/settings",label:"Settings",icon:Settings,grant:"settings"},
  {path:"/account",label:"My account",icon:UserRound}, {path:"/help",label:"Help",icon:CircleHelp},
];

function Overview({session,data}:{session:Session;data:Dashboard}) {
  const currency=data.currency;
  const reduceMotion=useReducedMotion();
  const metrics=[
    {label:"Sales value today",value:money(data.revenue,currency),icon:CircleDollarSign,tone:"blue",link:"/sales"},
    {label:"Sales recorded today",value:String(data.sales_count),icon:ClipboardList,tone:"green",link:"/sales"},
    ...(data.gross_profit!==undefined ? [{label:"Gross profit",value:money(data.gross_profit,currency),icon:Activity,tone:"violet",link:"/reports"}]:[]),
    ...(data.inventory_value!==undefined ? [{label:"Inventory value",value:money(data.inventory_value,currency),icon:Boxes,tone:"amber",link:"/journal"}]:[]),
  ];
  const points=data.recent_sales.slice().reverse().map((sale,index)=>({index:index+1,value:Number(sale.total),time:localTime(sale.created_at,session.business.timezone),amount:money(sale.total,currency)}));
  const shortcuts = [
    {path:"/sale",title:"Make a sale",text:"Enter the amount sold",icon:Plus,grant:"sales"},
    {path:"/inventory",title:session.permissions.includes("inventory") ? "Manage stock" : "Check stock",text:session.permissions.includes("inventory") ? "Add, edit or remove products" : "See what is available",icon:Boxes,grant:null},
    {path:"/expenses",title:"Record a cost",text:"Add or submit an expense",icon:CircleDollarSign,grant:"claims"},
    {path:"/reconciliation",title:"Check money",text:"Compare payments and cash",icon:ArrowDownUp,grant:"shifts"},
    {path:"/reconciliation?tab=debtors",title:"Debtors",text:"Customer balances and repayments",icon:CircleDollarSign,grant:"credit"},
    {path:"/reconciliation?tab=creditors",title:"Creditors",text:"Supplier balances and payments",icon:BookOpen,grant:"reconcile"},
    {path:"/reports",title:"See business results",text:"Sales, expenses and profit",icon:Activity,grant:"reports"},
    {path:"/investigations",title:"Read messages",text:"Questions and updates",icon:Bell,grant:"messages"},
  ].filter(item=>!item.grant || session.permissions.includes(item.grant));
  const lowPreview=data.products.filter(p=>p.tracks_stock && (p.low_stock || Number(p.available)===0));
  const attentionPanel=<section className="ol-attention" aria-label="Needs attention"><div><h2>Needs attention</h2><p>Review stock warnings and unread messages.</p></div><Link to="/inventory"><Boxes size={22}/><span><strong>{lowPreview.length}</strong><small>Stock warnings in preview{data.products.length>=100?" (first 100 products)":""}</small></span><ArrowRight size={16}/></Link><Link to="/investigations?tab=notifications"><Bell size={22}/><span><strong>{data.unread_count ?? "—"}</strong><small>Unread notifications</small></span><ArrowRight size={16}/></Link><Link to="/help"><CircleHelp size={22}/><span><strong>Quick guide</strong><small>English / Kiswahili</small></span><ArrowRight size={16}/></Link></section>;
  const shortcutPanel = <section className="ol-shortcuts" aria-label="Quick actions"><h2>What would you like to do?</h2><div className="ol-shortcut-grid">{shortcuts.map(({path,title,text,icon:Icon})=><Link key={path} to={path} className="ol-shortcut"><span className="ol-shortcut-icon"><Icon size={23}/></span><span><strong>{title}</strong><small>{text}</small></span><ArrowRight className="ol-shortcut-arrow" size={17}/></Link>)}</div></section>;
  return <><section className="ol-dashboard-intro"><div><span className="ol-dash-kicker">YOUR BUSINESS TODAY</span><h2>Welcome, {session.user.name || "there"}</h2><p>{session.role==="employee" ? "Choose what you need to do below." : "See how your business is doing and what needs your attention."}</p></div><span className="ol-dashboard-mark" aria-hidden="true"><Activity size={40}/></span></section>{session.role==="employee" && shortcutPanel}{session.role==="owner" && !data.products.length && <section className="panel ol-onboarding"><span className="ol-eyebrow">GET STARTED</span><h2>Set up your business, {session.user.name || "owner"}</h2><p>Review your settings and opening balances before recording real transactions.</p><div className="ol-onboard-links"><Link to="/settings">1 · Business settings <ArrowRight size={16}/></Link><Link to="/inventory">2 · Products and opening stock <ArrowRight size={16}/></Link><Link to="/reconciliation">3 · Money accounts and balances <ArrowRight size={16}/></Link><Link to="/team">4 · Invite your team <ArrowRight size={16}/></Link></div></section>}<div className="metric-grid">{metrics.map(({label,value,tone,icon:Icon,link},i)=>
    <motion.div key={label} initial={reduceMotion ? false : {opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{duration:.18,delay:i*.035}}>
      <Link to={link} className="metric"><span className={"metric-icon "+tone}><Icon size={19}/></span><span className="metric-label">{label}</span><motion.strong key={value} initial={reduceMotion ? false : {opacity:0,y:5}} animate={{opacity:1,y:0}} transition={{duration:.22}}>{value}</motion.strong></Link>
    </motion.div>)}</div>{session.role!=="employee" && shortcutPanel}{attentionPanel}{session.permissions.includes("reports") && <Suspense fallback={<p>Loading financial performance…</p>}><ManagementOverview session={session} day={data.business_date}/></Suspense>}<div className="overview-grid"><section className="panel sales-chart"><div className="panel-heading"><div><h2>Sales activity</h2><p>Amounts from sales recorded today</p></div><ArrowDownUp className="accent" size={19}/></div>
    {points.length ? <><div className="chart" role="img" aria-label={"Amounts of the latest " + points.length + " confirmed sales. Full values appear in the sales list."}>
      <Suspense fallback={<p>Loading chart…</p>}><SalesChart points={points}/></Suspense></div><Link className="inline-link" to="/sales">View sales <ArrowRight size={15}/></Link></> :
      <div className="empty chart-empty"><Activity/><p>No confirmed sales today.</p></div>}</section>
    <section className="panel"><div className="panel-heading"><div><h2>Stock available</h2><p>What is left to sell</p></div><Boxes className="accent" size={20}/></div>
    <ul className="record-list">{data.products.filter(p=>p.tracks_stock).slice(0,5).map(p=><li key={p.id}><div><strong>{p.name}</strong><small>{money(p.price,currency)} / {p.unit}</small></div><span>{decimalText(p.available ?? "0")} {p.unit}</span></li>)}</ul>
    {!data.products.some(p=>p.tracks_stock) && <p className="empty">No stock-tracked products yet.</p>}<Link to="/inventory" className="inline-link">View inventory <ArrowRight size={15}/></Link></section></div>
    {data.products.some(p=>p.tank_capacity && p.available!==null) && <section className="panel"><div className="panel-heading"><h2>Tank levels</h2><Link className="inline-link" to="/inventory">View inventory <ArrowRight size={14}/></Link></div><div className="tank-grid">{data.products.filter(p=>p.tank_capacity && p.available!==null).map(p=>{
      const percent=Math.min(100,Math.max(0,100*Number(p.available)/Number(p.tank_capacity)));
      return <div className="tank-card" key={p.id}><div className="tank" aria-hidden="true"><span style={{height:percent+"%"}}/></div><div><strong>{p.name}</strong><p>{decimalText(p.available!)} of {decimalText(p.tank_capacity!)} {p.unit}</p><progress aria-label={p.name+" tank level"} max={100} value={percent}/><small>{percent.toFixed(1)}% full{p.low_stock ? " · Low stock":""}</small></div></div>;
    })}</div></section>}
    <section className="panel"><div className="panel-heading"><h2>Recent sales</h2><Link to="/sales" className="inline-link">View all <ArrowRight size={14}/></Link></div>
    {data.recent_sales.length ? <ul className="record-list">{data.recent_sales.slice(0,5).map(s=><li key={s.id}><div><strong>{money(s.total,currency)}</strong><small>{s.id}</small></div><time dateTime={s.created_at}>{localTime(s.created_at,session.business.timezone)}</time></li>)}</ul> : <p className="empty">Confirmed transactions will appear here.</p>}</section>
    <div className="dual">{[{title:"Quantities sold today",rows:data.quantities_sold,empty:"No items sold today."},{title:"Today's stock additions",rows:data.additions_today,empty:"No additions today."}].map(group=>
      group.rows && <section className="panel" key={group.title}><h2>{group.title}</h2><ul className="record-list">{group.rows.map(row=><li key={row.product_id}><strong>{row.name}</strong><span>{decimalText(row.quantity)} {row.unit}</span></li>)}</ul>{!group.rows.length && <p className="empty">{group.empty}</p>}</section>)}</div>
  </>;
}

async function getProducts(signal: AbortSignal) {
  let offset:number|null=0;
  const products:Product[]=[];
  while(offset!==null) {
    const batch: {products:Product[];next_offset:number|null} = await api("products/?limit=100&offset="+offset,undefined,undefined,signal);
    products.push(...batch.products);
    offset=batch.next_offset;
  }
  return products;
}

function Workspace({session,onLogout,day,onReplaced,onClosed,invitationCodes,onDismissInvitationCodes}:{session:Session;invitationCodes:string[];onDismissInvitationCodes:()=>void;onLogout:()=>Promise<void>;day:string;onReplaced:(codes:string[])=>void;onClosed:()=>void}) {
  const location=useLocation();
  const navigate=useNavigate();
  const visited=useRef<string[]>([]);
  const currentRoute=location.pathname+location.search;
  useEffect(()=>{const history=visited.current;if(history.at(-1)!==currentRoute){history.push(currentRoute);if(history.length>30)history.shift();}},[currentRoute]);
  function back() {
    const history=visited.current;
    if(history.at(-1)===currentRoute)history.pop();
    const previous=history.at(-1);
    navigate(previous && previous!==currentRoute && pages.some(p=>p.path===previous.split("?")[0] && (!p.grant || session.permissions.includes(p.grant))) ? previous : "/",{replace:true});
  }
  const cache=useQueryClient();
  const links=pages.filter(page=>!page.grant || session.permissions.includes(page.grant));
  const page=links.find(p=>p.path===location.pathname);
  const [online,setOnline]=useState(navigator.onLine),[collapsed,setCollapsed]=useState(false),[dark,setDark]=useState(()=>localStorage.getItem("ol.theme")==="dark");
  const [message,setMessage]=useState("");
  const [security,setSecurity]=useState(false);
  const [largeText,setLargeText]=useState(()=>localStorage.getItem("ol.largeText")==="1");
  const pendingStore="ol.pending."+session.membership_id;
  const [pending,setPending]=useState<Pending | undefined>(()=>{const key=sessionStorage.getItem(pendingStore);return key ? {key}:undefined;});
  const onPending=(intent?:Pending)=>{setPending(intent);if(intent)sessionStorage.setItem(pendingStore,intent.key);else sessionStorage.removeItem(pendingStore);};
  useEffect(()=>{
    const net=()=>setOnline(navigator.onLine);
    window.addEventListener("online",net);window.addEventListener("offline",net);
    return ()=>{window.removeEventListener("online",net);window.removeEventListener("offline",net);};
  },[]);
  const dashboard=useQuery({queryKey:["dashboard",...scope(session),day],queryFn:({signal})=>api<Dashboard>("dashboard/",undefined,undefined,signal),retry:1,retryDelay:1500,refetchInterval:5000,refetchIntervalInBackground:false});
  useQuery({queryKey:["due-reminders",...scope(session),day],queryFn:({signal})=>api("notifications/reminders/",{},undefined,signal),
    enabled:session.permissions.includes("settings") && online,staleTime:Infinity,retry:1});
  const correctionCatalog = location.pathname==="/sales" && session.permissions.includes("corrections");
  const products=useQuery({queryKey:["products",...scope(session)],queryFn:({signal})=>getProducts(signal),enabled:location.pathname==="/sale" || location.pathname==="/inventory" || correctionCatalog,retry:1,refetchInterval:5000,refetchIntervalInBackground:false});
  async function refresh() {
    await Promise.all(["dashboard","products","sales","journals","reports"].map(key=>cache.invalidateQueries({queryKey:[key,...scope(session)]})));
  }
  const state = !online || dashboard.isError ? "Connection lost" : dashboard.isFetching ? "Synchronising" : "Connected";
  const date=dashboard.data?.business_date;
  const permitted=(path:string)=>links.some(p=>p.path===path);
  const productPage=location.pathname==="/sale" || location.pathname==="/inventory";
  const noProductsYet=productPage && (!products.data || products.isError) && !(pending && location.pathname==="/sale");
  return <div className={"workspace"+(dark ? " night":"")+(collapsed ? " collapsed":"")+(largeText ? " ol-large-text":"")}>
    <a className="skip" href="#content">Skip to content</a>
    <aside className="sidebar"><div className="sidebar-brand"><Brand/></div><div className="business-context"><span>{session.business.name.charAt(0).toUpperCase()}</span><div><strong>{session.business.name}</strong><small>{session.role==="owner" ? (session.co_owner ? "Co-owner" : "Employer / owner") : session.role==="manager" ? "Admin / manager" : "Employee"} workspace</small></div></div>
      <nav aria-label="Workspace">{[{title:"Daily work",paths:["/","/sale","/inventory","/sales","/expenses"]},{title:"Money & results",paths:["/reconciliation","/reports","/journal"]},{title:"Business",paths:["/investigations","/team","/settings"]},{title:"Personal",paths:["/account","/help"]}].map(group=>{const items=links.filter(p=>group.paths.includes(p.path));return items.length>0 && <div className="ol-nav-group" key={group.title}><p>{group.title}</p>{items.map(({path,label,icon:Icon})=><NavLink key={path} end to={path} title={label}><Icon size={19}/><span>{label}</span></NavLink>)}</div>;})}</nav>
      <div className="sidebar-foot"><span className="avatar">{(session.user.name || session.user.email).charAt(0).toUpperCase()}</span><div><strong>{session.user.name || session.user.email}</strong><small>{session.role}</small></div>
      <button title="Sign out" aria-label="Sign out" onClick={()=>void onLogout().catch(err=>setMessage(errorMessage(err)))}><LogOut size={18}/></button></div></aside>
    <div className="workspace-main"><header className="topbar"><div className="topcontext"><button className="icon-button sidebar-toggle" aria-label="Toggle sidebar" aria-expanded={!collapsed} onClick={()=>setCollapsed(!collapsed)}><Menu size={19}/></button>
      <span className="desktop-context">{session.business.name}</span><span className="mobile-brand"><Brand/></span></div>
      <div className="actions"><span className={"connection "+(state==="Connection lost" ? "disconnected":"")}>{state==="Connection lost" ? <WifiOff size={14}/> : <Wifi size={14}/>} {state}</span>
      <Link to="/investigations?tab=notifications" className="icon-button notice-link" aria-label={"Notifications"+(dashboard.data?.unread_count!==undefined ? ", "+dashboard.data.unread_count+" unread":"")}><Bell size={17}/>{Boolean(dashboard.data?.unread_count) && <sup>{dashboard.data!.unread_count}</sup>}</Link>
      <Link to="/account" className="icon-button" aria-label="My account"><UserRound size={18}/></Link><button className="icon-button ol-text-toggle" aria-label="Larger text" aria-pressed={largeText} onClick={()=>{localStorage.setItem("ol.largeText",largeText?"0":"1");setLargeText(!largeText);}}>Aa</button><button className="icon-button" aria-label={dark ? "Use light mode":"Use dark mode"} onClick={()=>{localStorage.setItem("ol.theme",dark ? "light":"dark");setDark(!dark);}}>{dark ? <Sun size={18}/> : <Moon size={18}/>}</button>
      <button className="icon-button mobile-signout" aria-label="Sign out from mobile" onClick={()=>void onLogout().catch(err=>setMessage(errorMessage(err)))}><LogOut size={17}/></button></div></header>
    <main className="content" id="content">{location.pathname!=="/" && <div className="ol-page-nav no-print"><button type="button" className="secondary" onClick={back}><ArrowLeft size={18}/>Back</button><Link to="/" className="ol-home-link"><Home size={16}/> Home</Link><span aria-hidden="true">/</span><span>{page?.label ?? "Workspace"}</span></div>}<div className="page-heading"><div><p className="date">{date ? new Intl.DateTimeFormat(undefined,{weekday:"long",day:"numeric",month:"long",year:"numeric",timeZone:"UTC"}).format(new Date(date+"T12:00:00Z")) : session.business.name}</p>
      <h1>{page?.label ?? "Workspace"}</h1>{location.pathname==="/" && <p>{session.role==="employee" ? (session.user.name || session.user.email)+" · "+session.business.name : "Sales, stock and money at a glance."}</p>}</div>
      {location.pathname==="/" && <div className="actions">{permitted("/sale") && <Button asChild><Link to="/sale"><Plus size={17}/>Record sale</Link></Button>}{permitted("/expenses") && <Button asChild className="expense-link"><Link to="/expenses">Submit expense</Link></Button>}</div>}</div>
      {session.demo_session ? <p className="ol-demo-banner" role="status">TEST WORKSPACE · Fictional data only · {session.role}</p> : session.local_password_only && <p className="ol-test-mode" role="status">Email and password sign-in · Keep your password private.</p>}
      {message && <p className="notice" role="alert">{message}</p>}
      {security && <Authenticator onReplaced={onReplaced}/>}
      {invitationCodes.length>0 && <section className="panel no-print"><h2>Welcome to {session.business.name}</h2><p>Your account is ready. Save these one-time recovery codes privately. They will not be shown again after dismissal or refresh.</p><details><summary>Show recovery codes</summary><ul className="recovery-codes">{invitationCodes.map(code=><li key={code}><code>{code}</code></li>)}</ul></details><button className="secondary" onClick={onDismissInvitationCodes}>Dismiss recovery codes</button></section>}
      {pending && location.pathname!=="/sale" && <Link className="notice" to="/sale">A sale is awaiting confirmation. Check submission status.</Link>}
      {noProductsYet ? <p className="panel" role="status">{products.isError ? errorMessage(products.error) : "Loading products…"}</p> :
      <Routes><Route path="/" element={dashboard.isError ? <div role="alert" className="panel">{errorMessage(dashboard.error)} <button className="secondary" onClick={()=>void dashboard.refetch()}>Retry</button></div> : dashboard.data ? <Overview session={session} data={dashboard.data}/> : <div className="panel skeleton" role="status">Loading workspace…</div>}/>
        {permitted("/sale") && <Route path="/sale" element={<SaleForm session={session} products={products.data ?? []} pending={pending} onPending={onPending} onRefresh={refresh} online={online}/>}/>}
        <Route path="/inventory" element={<Inventory session={session} products={products.data ?? []} refresh={refresh}/>}/>
        {permitted("/expenses") && <Route path="/expenses" element={<Suspense fallback={<p>Loading expenses…</p>}><Expenses session={session} day={day}/></Suspense>}/>}
        {permitted("/reconciliation") && <Route path="/reconciliation" element={<Suspense fallback={<p>Loading accounts…</p>}><Reconciliation session={session} day={day}/></Suspense>}/>}
        {permitted("/investigations") && <Route path="/investigations" element={<Suspense fallback={<p>Loading messages…</p>}><Investigations session={session} day={day}/></Suspense>}/>}
        {permitted("/reports") && <Route path="/reports" element={<Suspense fallback={<p>Loading reports…</p>}><Reports session={session} day={day}/></Suspense>}/>}
        {permitted("/sales") && <Route path="/sales" element={<Records key={"sales"+day} session={session} kind="sales" day={day} products={products.data} online={online}/>}/>}
        {permitted("/journal") && <Route path="/journal" element={<Records key={"journal"+day} session={session} kind="journals" day={day}/>}/>}
        {permitted("/team") && <Route path="/team" element={<Team session={session}/>}/>}
        {permitted("/settings") && <Route path="/settings" element={<Suspense fallback={<p>Loading business settings…</p>}><BusinessSettings session={session}/></Suspense>}/>}
        <Route path="/account" element={<>{session.demo_session ? <section className="panel"><h2>Test account</h2><p>This browser-only session has no password. Sign out when you finish testing. You cannot recover this guest identity after sign-out.</p></section>:<PersonalAccount session={session} onClosed={onClosed}/>}</>}/>
        <Route path="/help" element={<WorkspaceGuide session={session}/>}/>
        <Route path="*" element={<Navigate to="/" replace/>}/></Routes>}
      {dashboard.dataUpdatedAt>0 && <div className="last-sync"><Check size={14}/>Last sync {localTime(new Date(dashboard.dataUpdatedAt).toISOString(),session.business.timezone)} · {session.business.timezone}</div>}
      {session.role!=="employee" && !session.local_password_only && <button className="text-button account-security" aria-expanded={security} onClick={()=>setSecurity(!security)}>{security ? "Close account security":"Account security"}</button>}
    </main></div><nav className="mobile-nav" aria-label="Mobile workspace">{links.slice(0,4).map(({path,label,icon:Icon})=><NavLink end key={path} to={path}><Icon size={18}/><span>{label}</span></NavLink>)}
    {links.length>4 && <details className="mobile-more" key={location.pathname}><summary><Menu size={18}/>More</summary><div className="mobile-menu">{links.slice(4).map(({path,label,icon:Icon})=><NavLink end key={path} to={path}><Icon size={16}/>{label}</NavLink>)}</div></details>}</nav>
  </div>;
}

export default function App() {
  const navigate=useNavigate();
  const cache=useQueryClient();
  const [codes,setCodes]=useState<string[]>([]);
  const [invitationRecovery,setInvitationRecovery]=useState<{member:number;codes:string[]}>();
  const [signingOut,setSigningOut]=useState(false),[logoutError,setLogoutError]=useState("");
  const auth=useQuery({queryKey:["session"],queryFn:({signal})=>api<AuthState>("auth/session",undefined,undefined,signal),enabled:!signingOut,retry:false,refetchInterval:q=>q.state.data?.authenticated ? 5000:false,refetchIntervalInBackground:false});
  const session=auth.data?.authenticated ? auth.data : undefined;
  const timezone=session?.business.timezone ?? "UTC";
  const [day,setDay]=useState(()=>businessDay(timezone));
  useEffect(()=>{
    const update=()=>setDay(businessDay(timezone));
    update();const timer=window.setInterval(update,1000);
    document.addEventListener("visibilitychange",update);
    return ()=>{window.clearInterval(timer);document.removeEventListener("visibilitychange",update);};
  },[timezone]);
  const sessionScope=session && !auth.isError ? JSON.stringify([...scope(session),day]) : "";
  const prior=useRef(sessionScope);
  useEffect(()=>{
    if(prior.current!==sessionScope) {
      cache.removeQueries({type:"inactive",predicate:q=>q.queryKey[0]!=="session"});
      prior.current=sessionScope;
    }
  },[cache,sessionScope]);
  if(signingOut) return <main className="status-screen" role="status"><Brand/><p>Signing out…</p></main>;
  if(codes.length) return <main className="status-screen"><Brand/><h1>Save your new recovery codes</h1><p>Keep these single-use codes in a private place. Your sessions have been signed out.</p><ul className="recovery-codes">{codes.map(code=><li key={code}><code>{code}</code></li>)}</ul><button onClick={()=>{setCodes([]);void auth.refetch();}}>I have saved my codes</button></main>;
  if(auth.isError) return <main className="status-screen"><Brand/><h1>Workspace unavailable</h1><p>{errorMessage(auth.error)}</p><button onClick={()=>void auth.refetch()}>Reconnect</button></main>;
  if(auth.isPending) return <main className="status-screen" role="status"><Brand/><p>Connecting to your workspace…</p></main>;
  if(!session && auth.data?.authenticated===false && auth.data.demo_available && !(window.location.pathname==="/login" && new URLSearchParams(window.location.search).get("owner")==="1")) return <DemoEntry onLogin={s=>{navigate("/",{replace:true});cache.setQueryData(["session"],s);}}/>;
  if(!session && ["","/welcome"].includes(window.location.pathname.replace(/\/$/, ""))) return <Welcome/>;
  if(!session) return <Auth onLogin={(s,recovery)=>{setInvitationRecovery(recovery?{member:s.membership_id,codes:recovery}:undefined);navigate("/",{replace:true});cache.setQueryData(["session"],s);}}/>;
  const logout=async()=>{
    setSigningOut(true);setLogoutError("");setInvitationRecovery(undefined);
    try {
      await cache.cancelQueries();
      const signedOut=await api<{authenticated:false;demo_available?:boolean}>("auth/logout",{});
      navigate("/login",{replace:true});
      cache.setQueryData(["session"],signedOut);
      cache.removeQueries({predicate:q=>q.queryKey[0]!=="session"});
    } catch(error) {setLogoutError(errorMessage(error));}
    finally {setSigningOut(false);}
  };
  if(window.location.pathname.replace(/\/$/, "")==="/join" && (new URLSearchParams(window.location.hash.slice(1)).has("invite") || new URLSearchParams(window.location.hash.slice(1)).has("demo"))) return <main className="status-screen"><Brand/><h1>You are already signed in</h1><p>Open the shared link in a separate browser or sign out and reopen the original link to join as another person.</p><button onClick={()=>void logout()}>Sign out</button>{logoutError && <p role="alert">{logoutError}</p>}<Link to="/">Return to your workspace</Link></main>;
  return <>{logoutError && <p role="alert" className="notice">{logoutError}</p>}<Workspace key={sessionScope} invitationCodes={invitationRecovery?.member===session.membership_id?invitationRecovery.codes:[]} onDismissInvitationCodes={()=>setInvitationRecovery(undefined)} session={session} onLogout={logout} day={day} onClosed={()=>{void cache.cancelQueries();navigate("/login",{replace:true});cache.setQueryData(["session"],{authenticated:false});cache.removeQueries({predicate:q=>q.queryKey[0]!=="session"});}} onReplaced={newCodes=>{setCodes(newCodes);cache.setQueryData(["session"],{authenticated:false});cache.removeQueries({predicate:q=>q.queryKey[0]!=="session"});}}/></>;
}
