import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, ShieldCheck } from "lucide-react";
import { api, errorMessage } from "./api";

type Mode = "local" | "email" | "disabled";
export function OwnerSignup({back}: {back: () => void}) {
  const config=useQuery({queryKey:["owner-signup-availability"],queryFn:()=>api<{mode:Mode}>("auth/owner-signup"),retry:false});
  const [step,setStep]=useState(0),[busy,setBusy]=useState(false),[error,setError]=useState("");
  const [email,setEmail]=useState(""),[token,setToken]=useState(""),[secret,setSecret]=useState("");
  const [codes,setCodes]=useState<string[]>([]);
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form=new FormData(event.currentTarget);
    setBusy(true);setError("");
    try {
      if(step===0) {await api("auth/owner-signup/start",{email:email.trim()});setStep(1);}
      else if(step===1) {const result=await api<{enrollment_secret:string}>("auth/owner-signup/enroll",{email:email.trim(),token:token.trim()});setSecret(result.enrollment_secret);setStep(2);}
      else if(step===2) {
        if(form.get("password")!==form.get("confirm")) {setError("Passwords do not match.");return;}
        const result=await api<{recovery_codes:string[]}>("auth/owner-signup/finish",{email:email.trim(),token:token.trim(),name:form.get("name"),password:form.get("password"),business_name:form.get("business_name"),category:form.get("category"),currency:form.get("currency"),timezone:form.get("timezone"),code:form.get("code")});
        setCodes(result.recovery_codes);setSecret("");setToken("");setStep(3);
      }
    } catch(e) {setError(errorMessage(e));} finally {setBusy(false);}
  }
  if(config.isPending) return <p role="status">Checking registration availability…</p>;
  if(config.isError || config.data.mode==="disabled") return <><h2>Create a business</h2><p className="notice">New business registration is currently closed. Existing accounts and invitations still work.</p><button className="secondary" onClick={back}>Back to sign in</button></>;
  return <div className="signup-flow"><ShieldCheck className="accent" size={28}/><div className="signup-progress" aria-label={`Step ${step+1} of 4`}>{["Email","Verify","Business & security","Ready"].map((label,i)=><span key={label} aria-current={step===i?"step":undefined} className={i<=step?"current":""}>{i+1}. {label}</span>)}</div>
    <h2>{["Create your business","Verify your email","Set up your workspace","Your business is ready"][step]}</h2>
    {error && <p role="alert" className="notice">{error}</p>}
    {step===3 ? <><CheckCircle2 className="accent"/><p>Save your single-use recovery codes privately. Sign in with your new password and the next authenticator code.</p><ul className="recovery-codes">{codes.map(code=><li key={code}><code>{code}</code></li>)}</ul><button onClick={back}>I have saved my codes — sign in</button></> : <form onSubmit={submit} key={step}>
      {step===0 && <><p>Set up a new, isolated business workspace. Employees should use an invitation instead.</p><label>Email address<input required type="email" maxLength={254} autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label></>}
      {step===1 && <><p>Verification for <strong>{email}</strong>.</p>{config.data.mode==="local" ? <p className="notice">Local preview only. In your private project terminal run <code>docker compose exec app python manage.py issue_owner_signup</code> and enter the same fictional email. Paste the resulting code here.</p> : <p>Check your inbox for your verification code. It expires in 20 minutes.</p>}<label>Verification code<textarea required rows={3} maxLength={2048} autoComplete="off" value={token} onChange={e=>setToken(e.target.value)}/></label></>}
      {step===2 && <><label>Full name<input required name="name" maxLength={120} autoComplete="name"/></label><label>Business name<input required name="business_name" maxLength={160} autoComplete="organization"/></label><label>Business category<select name="category" defaultValue="Retail"><option>Retail</option><option>Fuel distribution</option><option>Wholesale</option><option>Services</option><option>Agriculture</option><option>Other</option></select></label><div className="signup-pair"><label>Currency<select name="currency" defaultValue="KES">{["KES","GBP","USD","EUR","ZAR","CAD","AUD","NGN","GHS"].map(c=><option key={c}>{c}</option>)}</select></label><label>Business timezone<input name="timezone" required maxLength={64} defaultValue={Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"}/></label></div><label>Password<input required type="password" name="password" minLength={12} maxLength={256} autoComplete="new-password"/></label><label>Confirm password<input required type="password" name="confirm" minLength={12} maxLength={256} autoComplete="new-password"/></label><p className="notice">Add a time-based six-digit account in your authenticator using this private key. Do not share it.<code className="token">{secret}</code></p><label>Authenticator code<input required name="code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code"/></label></>}
      <button disabled={busy}>{busy?"Please wait…":["Continue","Verify email","Create secure business"][step]}<ArrowRight size={16}/></button>
      {step>0 && <button type="button" className="secondary" disabled={busy} onClick={()=>{setStep(0);setSecret("");setToken("");setError("");}}>Start verification again</button>}
    </form>}
    {step!==3 && <button className="text-button" disabled={busy} onClick={back}>Back to sign in</button>}
  </div>;
}
