import { useState, type FormEvent } from "react";
import { ArrowRight, MailCheck, ShieldCheck } from "lucide-react";
import { api, errorMessage } from "./api";

const roles: Record<string,string> = {co_owner:"Co-owner",manager:"Administrator",employee:"Employee"};
export function AcceptInvitation({ token }: {token:string}) {
  const [email,setEmail]=useState(""),[code,setCode]=useState(""),[password,setPassword]=useState("");
  const [confirm,setConfirm]=useState(""),[name,setName]=useState("");
  const [invite,setInvite]=useState<{business:string;role:string}>(),[codes,setCodes]=useState<string[]>([]);
  const [busy,setBusy]=useState(false),[message,setMessage]=useState("");
  async function requestCode(event:FormEvent<HTMLFormElement>) {
    event.preventDefault(); if(busy)return;setBusy(true);setMessage("");setCode("");
    try {setInvite(await api<{business:string;role:string}>("auth/invitation/start",{token,email:email.trim()}));setMessage("Check your email for six numbers. Use the latest code.");}
    catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}
  }
  async function accept(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(busy)return;
    if(password!==confirm){setMessage("Passwords do not match.");return;}
    setBusy(true);setMessage("");
    try {const result=await api<{recovery_codes:string[]}>("auth/invitation/accept",{token,email:email.trim(),code,password,name});setCodes(result.recovery_codes);setPassword("");setConfirm("");setCode("");window.history.replaceState(null,"","/join");}
    catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}
  }
  if(codes.length) return <><ShieldCheck size={30} className="accent"/><h2>You're in!</h2><p>Your email is verified and your account is ready. Save these private recovery codes. They are shown only once.</p><ul className="recovery-codes">{codes.map(c=><li key={c}><code>{c}</code></li>)}</ul><a className="ol-discover" href="/login">Sign in to your business <ArrowRight size={16}/></a></>;
  return <><MailCheck className="accent" size={30}/><h2>Accept invitation</h2><p>{invite?`Join ${invite.business} as ${roles[invite.role] ?? "team member"}.`:"Use the email address your business owner invited."}</p>
    <form onSubmit={requestCode}><label>Email<input required type="email" autoComplete="email" value={email} readOnly={!!invite} onChange={e=>setEmail(e.target.value)}/></label><button disabled={busy}>{invite?"Send a new code":"Send verification code"}</button></form>
    {message && <p className="notice" role="status">{message}</p>}
    {invite && <form onSubmit={accept}><label>Email verification code<input required autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={code} onChange={e=>setCode(e.target.value)}/></label><label>Your name (optional)<input autoComplete="name" maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></label><label>Password<input required type="password" minLength={12} autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)}/></label><label>Confirm password<input required type="password" minLength={12} autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)}/></label><button disabled={busy}>Accept invitation and create account <ArrowRight size={16}/></button></form>}
    <p className="ol-help">Your owner chooses your access. Once registered, sign in with your own email and password. Privileged production accounts may require an authenticator.</p><a className="text-button" href="/login">Already registered? Sign in</a></>;
}
