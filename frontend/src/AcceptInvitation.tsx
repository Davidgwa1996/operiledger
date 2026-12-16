import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Building2, MailCheck, ShieldCheck, Users } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { api, errorMessage, type Session } from "./api";

const roles: Record<string,string> = {co_owner:"Co-owner",manager:"Administrator",employee:"Employee"};
type Invitation = {business:string;role:string;email:string;invited_by:string;expires_at:string};
type Joined = {recovery_codes:string[];session?:Session};
export function AcceptInvitation({ token, onLogin }: {token:string;onLogin:(session:Session,codes?:string[])=>void}) {
  const reduce=useReducedMotion();
  const preview=useQuery({queryKey:["invitation-preview",token],queryFn:()=>api<Invitation>("auth/invitation/preview",{token}),retry:false,refetchOnWindowFocus:false,staleTime:Infinity,gcTime:0});
  const [step,setStep]=useState<"invite"|"account"|"done">("invite");
  const [code,setCode]=useState(""),[password,setPassword]=useState(""),[confirm,setConfirm]=useState(""),[name,setName]=useState("");
  const [codes,setCodes]=useState<string[]>([]),[busy,setBusy]=useState(false),[sent,setSent]=useState(false),[message,setMessage]=useState("");
  const invite=preview.data;
  async function requestCode() {
    if(busy||!invite)return;setBusy(true);setMessage("");setCode("");setSent(false);
    try {await api("auth/invitation/start",{token,email:invite.email});setSent(true);setMessage("Check your inbox or spam folder for the six-digit email verification code.");}
    catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}
  }
  async function accept(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(busy||!invite||!sent)return;
    if(password!==confirm){setMessage("Passwords do not match.");return;}
    setBusy(true);setMessage("");
    try {
      const result=await api<Joined>("auth/invitation/accept",{token,email:invite.email,code,password,name,open_workspace:true});
      setPassword("");setConfirm("");setCode("");
      if(result.session){onLogin(result.session,result.recovery_codes);return;}
      window.history.replaceState(null,"","/login");setCodes(result.recovery_codes);setStep("done");
    }catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}
  }
  if(step==="done") return <><ShieldCheck size={30} className="accent"/><h2>Account created</h2><p>Save your private recovery codes, then sign in. Your business may require additional security setup.</p><ul className="recovery-codes">{codes.map(c=><li key={c}><code>{c}</code></li>)}</ul><a className="ol-discover" href="/login">Sign in to your business <ArrowRight size={16}/></a></>;
  if(preview.isPending) return <p role="status">Checking your invitation…</p>;
  if(preview.isError||!invite) return <><ShieldCheck size={30} className="accent"/><h2>Invitation unavailable</h2><p role="alert">{errorMessage(preview.error)}</p><button type="button" onClick={()=>void preview.refetch()}>Try again</button><a className="text-button" href="/login">Back to sign in</a></>;
  return <motion.div key={step} initial={reduce?false:{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{duration:0.18}} className="space-y-4">
    <div className="rounded-2xl bg-[#10243D] p-5 text-white"><Building2 size={28} className="mb-3 text-[#99F6E4]"/><p className="!text-[#99F6E4] text-sm font-semibold">YOU HAVE BEEN INVITED</p><h2 className="!text-white break-words">{invite.business}</h2><p className="!text-white">Invited by {invite.invited_by}</p><p className="!text-white"><Users size={16} className="inline mr-2"/>{roles[invite.role]??"Team member"}</p></div>
    {step==="invite" ? <><h2>Join {invite.business}</h2><p>This invitation is for {invite.email}. Your role is assigned by your business and cannot be changed.</p><p className="ol-help">Expires {new Date(invite.expires_at).toLocaleString()}</p><button type="button" onClick={()=>setStep("account")}>Accept invitation <ArrowRight size={16}/></button></> : <><h2>Create your account</h2><form onSubmit={accept}>
      <label>Full name<input required autoComplete="name" maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></label>
      <label>Email address<input type="email" autoComplete="email" value={invite.email} readOnly/></label>
      <button className="secondary" type="button" disabled={busy} onClick={()=>void requestCode()}><MailCheck size={16}/>{sent?"Send a new code":"Verify email"}</button>
      {sent && <label>Email verification code<input required autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={code} onChange={e=>setCode(e.target.value)}/></label>}
      {message && <p className="notice" role="status">{message}</p>}
      <label>Password<input required type="password" minLength={12} maxLength={256} autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)}/></label>
      <label>Confirm password<input required type="password" minLength={12} maxLength={256} autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)}/></label>
      <button disabled={busy||!sent||!/^\d{6}$/.test(code)}>Join {invite.business} <ArrowRight size={16}/></button>
    </form><button className="text-button" type="button" onClick={()=>setStep("invite")}>Back to invitation</button></>}
    <p className="ol-help">Your business controls your access. Use your own email and password next time.</p><a className="text-button" href="/login">Already registered? Sign in</a>
  </motion.div>;
}
