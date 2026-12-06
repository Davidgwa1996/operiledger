import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, ShieldCheck } from "lucide-react";
import { api, errorMessage } from "./api";
import { currencies, currencyLabel } from "./ProductPresets";

type Mode = "local" | "email" | "disabled";
export function OwnerSignup({back}: {back: () => void}) {
  const config=useQuery({queryKey:["owner-signup-availability"],queryFn:()=>api<{mode:Mode;local_password_only?:boolean}>("auth/owner-signup"),retry:false});
  const [step,setStep]=useState(0),[busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
  const [email,setEmail]=useState(""),[token,setToken]=useState(""),[secret,setSecret]=useState("");
  const [codes,setCodes]=useState<string[]>([]);
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form=new FormData(event.currentTarget);
    setBusy(true);setError("");setNotice("");
    try {
      if(step===0) {await api("auth/owner-signup/start",{email:email.trim()});setStep(1);}
      else if(step===1) {const result=await api<{enrollment_secret?:string;local_password_only?:boolean}>("auth/owner-signup/enroll",{email:email.trim(),token:token.trim()});setSecret(result.enrollment_secret ?? "");setStep(2);}
      else if(step===2) {
        if(form.get("password")!==form.get("confirm")) {setError("Passwords do not match.");return;}
        const result=await api<{recovery_codes:string[]}>("auth/owner-signup/finish",{email:email.trim(),token:token.trim(),name:form.get("name"),password:form.get("password"),business_name:form.get("business_name"),category:form.get("category"),currency:form.get("currency"),timezone:form.get("timezone"),...(config.data?.local_password_only ? {} : {code:form.get("code")})});
        setCodes(result.recovery_codes);setSecret("");setToken("");setStep(3);
      }
    } catch(e) {setError(errorMessage(e));} finally {setBusy(false);}
  }
  async function resend() {
    setBusy(true);setError("");setToken("");setNotice("");
    try {await api("auth/owner-signup/start",{email:email.trim()});setNotice("A new code was requested. Check your inbox and use the latest code.");}
    catch(e) {setError(errorMessage(e));} finally {setBusy(false);}
  }
  if(config.isPending) return <p role="status">Checking registration availability…</p>;
  if(config.isError || config.data.mode==="disabled") return <><h2>Create a business</h2><p className="notice">New business registration is currently closed. Existing accounts and invitations still work.</p><button className="secondary" onClick={back}>Back to sign in</button></>;
  return <div className="signup-flow"><ShieldCheck className="accent" size={28}/><div className="signup-progress" aria-label={`Step ${step+1} of 4`}>{["Email","Verify",config.data.local_password_only ? "Business" : "Business & security","Ready"].map((label,i)=><span key={label} aria-current={step===i?"step":undefined} className={i<=step?"current":""}>{i+1}. {label}</span>)}</div>
    <h2>{["Create your business","Verify your email","Set up your workspace","Your business is ready"][step]}</h2>
    {error && <p role="alert" className="notice">{error}</p>}{notice && <p role="status" className="ol-help">{notice}</p>}
    {step===3 ? <><CheckCircle2 className="accent"/><p>Save your single-use recovery codes privately. {config.data.local_password_only ? "Sign in with your email and password." : "Sign in with your new password and the next authenticator code."}</p><ul className="recovery-codes">{codes.map(code=><li key={code}><code>{code}</code></li>)}</ul><button onClick={back}>I have saved my codes — sign in</button></> : <form onSubmit={submit} key={step}>
      {step===0 && <><p>Are you the owner? Enter your email to create a new business. If you work for an existing business, go back and use an invitation.</p><label>Email address<input required type="email" maxLength={254} autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label></>}
      {step===1 && <><p>Verification for <strong>{email}</strong>.</p>{config.data.mode==="local" ? <p className="notice">Local preview only. In your private project terminal run <code>docker compose exec app python manage.py issue_owner_signup</code> and enter the same fictional email. Paste the resulting code here.</p> : <p>Open your email and enter the six numbers we sent. Check Spam or Junk if you cannot find the message. The code lasts 20 minutes. Use this same browser.</p>}<label>Verification code{config.data.mode==="local" ? <textarea required rows={3} maxLength={2048} autoComplete="off" value={token} onChange={e=>setToken(e.target.value)}/> : <input className="ol-code-input" required inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code" value={token} onChange={e=>setToken(e.target.value.replace(/[^0-9]/g,""))}/>}</label>{config.data.mode==="email" && <button className="text-button" type="button" disabled={busy} onClick={()=>void resend()}>Send a new code</button>}</>}
      {step===2 && <><label>Full name<input required name="name" maxLength={120} autoComplete="name"/></label><label>Business name<input required name="business_name" maxLength={160} autoComplete="organization"/></label><label>Business category<select name="category" defaultValue="Retail"><option>Retail</option><option>Fuel distribution</option><option>Wholesale</option><option>Services</option><option>Agriculture</option><option>Other</option></select></label><div className="signup-pair"><label>Currency<select name="currency" defaultValue="KES">{currencies.map(c=><option key={c} value={c}>{currencyLabel(c)}</option>)}</select></label><label>Business timezone<input name="timezone" list="ol-timezones" required maxLength={64} defaultValue={Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"}/><datalist id="ol-timezones">{["Africa/Nairobi","Europe/London","Africa/Lagos","Africa/Johannesburg","America/New_York","UTC"].map(zone=><option key={zone} value={zone}/>)}</datalist></label></div><p className="ol-help">Choose a password with at least 12 characters. A few unrelated words can be easier to remember.</p><label>Password<input required type="password" name="password" minLength={12} maxLength={256} autoComplete="new-password"/></label><label>Confirm password<input required type="password" name="confirm" minLength={12} maxLength={256} autoComplete="new-password"/></label>{config.data.local_password_only ? <p className="ol-help">Local testing: sign in with email and password. Authenticator setup is not required here.</p> : <><p className="notice">Secure your account: open an authenticator app on your phone, choose to add an account using a setup key, enter this private key, then type the six numbers shown. Do not share the key.<code className="token">{secret}</code></p><label>Authenticator code<input required name="code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code"/></label></>}</>}
      <button disabled={busy}>{busy?"Please wait…":["Continue","Verify email","Create secure business"][step]}<ArrowRight size={16}/></button>
      {step>0 && <button type="button" className="secondary" disabled={busy} onClick={()=>{setStep(0);setSecret("");setToken("");setError("");setNotice("");}}>Change email / start again</button>}
    </form>}
    {step!==3 && <button className="text-button" disabled={busy} onClick={back}>Back to sign in</button>}
  </div>;
}
