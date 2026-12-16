import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowRight, Boxes, BriefcaseBusiness, ChartNoAxesCombined, Copy, FlaskConical, Users } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { Brand } from "./Auth";
import { api, errorMessage, type Session } from "./api";
import "./demo.css";

const roles = [
  {value:"owner",title:"Business owner",detail:"Manage stock, pricing, team, debts and profit.",icon:BriefcaseBusiness},
  {value:"employee",title:"Employee",detail:"Record sales, check stock and submit expenses.",icon:Users},
  {value:"manager",title:"Manager",detail:"Try daily operations without owner-level editing.",icon:ChartNoAxesCombined},
] as const;

export function DemoEntry({onLogin}:{onLogin:(session:Session)=>void}) {
  const reduce=useReducedMotion();
  const [link]=useState(()=>new URLSearchParams(window.location.hash.slice(1)).get("demo") ?? "");
  const [role,setRole]=useState<string>(link?"employee":"owner");
  const [preview,setPreview]=useState<{business:string;owner:string}>();
  const [name,setName]=useState(""),[business,setBusiness]=useState("");
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  const lock=useRef(false);
  useEffect(()=>{
    if(!link)return;
    const controller=new AbortController();
    void api<{business:string;owner:string}>("auth/demo/preview",{link},undefined,controller.signal).then(setPreview).catch(e=>{if(!controller.signal.aborted)setError(errorMessage(e));});
    return ()=>controller.abort();
  },[link]);
  async function join(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();if(lock.current)return;
    lock.current=true;setBusy(true);setError("");
    try {
      const result=await api<Session>("auth/demo/join",{name:name.trim(),role,...(link?{link}:{business_name:business.trim() || "Sample fuel & retail"})});
      onLogin(result);
    } catch(e) {setError(errorMessage(e));}
    finally {lock.current=false;setBusy(false);}
  }
  return <main className="ol-welcome ol-demo"><header className="ol-welcome-nav"><Brand/><span className="ol-demo-chip"><FlaskConical size={16}/> Testing version</span></header>
    <div className="ol-demo-layout"><motion.section className="ol-demo-story" initial={reduce?false:{opacity:0,y:10}} animate={{opacity:1,y:0}} transition={{duration:.22}}>
      <div className="ol-eyebrow">OPERILEDGER TEST WORKSPACE</div>
      <h1>{link?<>Join your test team.<br/><em>Work together.</em></>:<>Try your business.<br/><em>See it in motion.</em></>}</h1>
      <p>Explore sales, stock, expenses and outstanding payments. No email codes, passwords or approval required.</p>
      <div className="ol-demo-illustration" aria-label="Illustrative workflow: stock, sales and business results"><div><Boxes size={30}/><strong>Stock</strong><small>1,000 L</small></div><ArrowRight size={20}/><div><Users size={30}/><strong>Sales</strong><small>10 L sold</small></div><ArrowRight size={20}/><div><ChartNoAxesCombined size={30}/><strong>Results</strong><small>Automatic</small></div></div>
      <p className="ol-demo-warning">Use made-up details and transactions only. These are temporary fictional workspaces, not live business records.</p>
    </motion.section>
    <motion.section className="panel ol-demo-join" initial={reduce?false:{opacity:0,y:10}} animate={{opacity:1,y:0}} transition={{duration:.25}}>
      {link?<><h2>{preview?preview.business:"Join a test workspace"}</h2><p>{preview?`Shared by ${preview.owner}. Choose a staff role.`:"Checking the shared test workspace…"}</p></>:<><h2>Join as</h2><p>Choose your role and start testing immediately.</p></>}
      <form onSubmit={join}><fieldset disabled={busy || Boolean(link && !preview)}>
        <div className="ol-demo-roles">{roles.filter(r=>!link || r.value!=="owner").map(({value,title,detail,icon:Icon})=><label className={"ol-demo-role "+(role===value?"selected":"")} key={value}><input type="radio" name="demo-role" value={value} checked={role===value} onChange={()=>setRole(value)}/><Icon size={23}/><span><strong>{title}</strong><small>{detail}</small></span></label>)}</div>
        <label>Your test name<input required maxLength={120} value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Alex"/></label>
        {!link && <label>Test business name (optional)<input maxLength={120} value={business} onChange={e=>setBusiness(e.target.value)} placeholder="e.g. Sample fuel shop"/></label>}
      </fieldset>
      {error && <p role="alert" className="notice">{error}</p>}
      <button disabled={busy || Boolean(link && !preview)}>{busy?"Preparing your workspace…":"Join now"}<ArrowRight size={18}/></button></form>
      <small>Keep this browser session open. Signing out or losing browser data ends your test account access.</small>{link && <a href="/">Start a separate test workspace</a>}
    </motion.section></div>
  </main>;
}

export function DemoShare() {
  const [link,setLink]=useState(""),[message,setMessage]=useState(""),[busy,setBusy]=useState(false);
  async function generate() {
    setBusy(true);setMessage("");
    try {const r=await api<{link:string}>("auth/demo/share",{});setLink(window.location.origin+"/join#demo="+encodeURIComponent(r.link));}
    catch(e){setMessage(errorMessage(e));}finally{setBusy(false);}
  }
  async function copy(){
    try{await navigator.clipboard.writeText(link);setMessage("Copied. Send this link to your test team.");}
    catch{setMessage("Select and copy the link manually.");}
  }
  return <section className="panel ol-demo-share"><FlaskConical size={24}/><h2>Share this test business</h2><p>Anyone with this link can join as a test employee or manager without verification. The link lasts 48 hours. No one can join this business as owner.</p><button type="button" onClick={()=>void generate()} disabled={busy}>{busy?"Preparing…":"Create team testing link"}</button>
  {link && <><label>Team testing link<input readOnly value={link} onFocus={e=>e.currentTarget.select()}/></label><button type="button" className="secondary" onClick={()=>void copy()}><Copy size={16}/>Copy link</button></>}{message && <p role="status">{message}</p>}</section>;
}
