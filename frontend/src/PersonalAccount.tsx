import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, KeyRound, LogOut, ShieldCheck, UserRound } from "lucide-react";
import { api, errorMessage, scope, type Session } from "./api";
import { CommandForm } from "./CommandForm";

type Account = {email:string; name:string; role:string; business:string; status:string; closure_requested_at:string|null; erasure_requested_at:string|null};
type Result = {status:string; authenticated?:false};
type Action = "change_password" | "sign_out_all" | "close_account" | "request_closure" | "request_erasure";

export function PersonalAccount({session,onClosed}:{session:Session;onClosed:()=>void}) {
  const cache=useQueryClient();
  const [action,setAction]=useState<Action>();
  const [notice,setNotice]=useState("");
  const account=useQuery({queryKey:["personal-account",...scope(session)],queryFn:({signal})=>api<Account>("auth/account",undefined,undefined,signal)});
  const founder=session.role==="owner" && !session.co_owner;
  const needsFactor=session.role!=="employee" && !session.local_password_only;
  const profile=account.data;
  const closeAction=founder ? "request_closure" : "close_account";
  const closing=action===closeAction;
  const erasing=action==="request_erasure";
  function download() {
    if(!profile)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(profile,null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="operiledger-my-profile.json";link.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return <div className="ol-account-layout">
    <section className="panel ol-account-card"><div className="ol-account-heading"><span className="ol-account-icon"><UserRound/></span><div><h2>My profile</h2><p>Your own account, not business settings.</p></div></div>
      <dl className="report-figures"><div><dt>Name</dt><dd>{session.user.name || "Not provided"}</dd></div><div><dt>Email</dt><dd>{session.user.email}</dd></div><div><dt>Business</dt><dd>{session.business.name}</dd></div><div><dt>Role</dt><dd>{founder?"Original owner":session.co_owner?"Co-owner":session.role==="manager"?"Administrator":"Employee"}</dd></div></dl>
      {account.error && <p role="alert">{errorMessage(account.error)}</p>}
      <button className="secondary" disabled={!profile} onClick={download}><Download size={17}/>Download my profile</button><p className="ol-help">Downloads basic account details only. For a complete personal-data request, contact the service operator or your business.</p>
    </section>
    <section className="panel ol-account-card"><div className="ol-account-heading"><span className="ol-account-icon"><ShieldCheck/></span><div><h2>Security</h2><p>Protect your access on every device.</p></div></div>
      <button className="secondary" onClick={()=>{setAction("change_password");setNotice("");}}><KeyRound size={18}/>Change password</button>
      <button className="secondary" onClick={()=>{setAction("sign_out_all");setNotice("");}}><LogOut size={18}/>Sign out all devices</button>
      <p className="ol-help">Both actions require your current password and, where enabled, your authenticator. You will need to sign in again.</p>
    </section>
    <section className="panel ol-account-card ol-account-danger"><h2>Close account</h2><p>{founder?"Original ownership is protected. Request a reviewed closure so financial records, outstanding obligations and other users are not stranded. Your account stays active until an authorised operator completes the review.":"Permanently disable your sign-in and leave this business. Your previous sales and other required records remain available to authorised business users. This does not erase legally retained personal data."}</p>
      {profile?.closure_requested_at ? <p role="status">Closure requested on {new Date(profile.closure_requested_at).toLocaleDateString()}. Contact the service operator for review.</p> : <button className="secondary ol-archive-action" onClick={()=>{setAction(closeAction);setNotice("");}}>{founder?"Request account closure":"Close my account"}</button>}
      {notice && <p role="status" className="notice">{notice}</p>}
      <h3>Personal data</h3><p>Request a review of personal information that is no longer needed. This request does not erase financial or legal records automatically.</p>
      {profile?.erasure_requested_at ? <p role="status">Erasure request recorded on {new Date(profile.erasure_requested_at).toLocaleDateString()}.</p> : <button className="secondary" onClick={()=>{setAction("request_erasure");setNotice("");}}>Request personal-data erasure</button>}
    </section>
    {action && <section className="panel ol-account-card ol-account-confirm" aria-label="Confirm account action"><h2>{action==="change_password"?"Change your password":action==="sign_out_all"?"Sign out all devices":erasing?"Request personal-data erasure":founder?"Request account closure":"Permanently close your account"}</h2>
      <p>{(closing||erasing)?"This is a sensitive account action. Confirm your identity before continuing.":"Confirm your identity to continue."}</p>
      <CommandForm<Result> key={action} endpoint="auth/account" noKey label={action==="change_password"?"Save new password":action==="sign_out_all"?"Confirm sign out everywhere":erasing?"Submit erasure request":founder?"Submit closure request":"Confirm permanent closure"} build={v=>{
        if(action==="change_password" && v.new_password!==v.repeat_password)throw Error("New passwords do not match.");
        return {action,password:v.password,...(needsFactor?{code:v.code}:{}),...(action==="change_password"?{new_password:v.new_password}:{}),...((closing||erasing)?{confirmation:v.confirmation}:{})};
      }} onSaved={result=>{if(result.authenticated===false){onClosed();return;}setAction(undefined);setNotice(result.status==="erasure_requested"?"Erasure request recorded. No data has been erased yet.":"Closure request recorded. Account remains active pending review.");void cache.invalidateQueries({queryKey:["personal-account",...scope(session)]});}}>
        <label>Current password<input type="password" name="password" required autoComplete="current-password" maxLength={256}/></label>
        {needsFactor && <label>Authenticator or recovery code<input name="code" required autoComplete="one-time-code" maxLength={64}/></label>}
        {action==="change_password" && <><label>New password<input name="new_password" type="password" required autoComplete="new-password" minLength={12} maxLength={256}/></label><label>Repeat new password<input name="repeat_password" type="password" required autoComplete="new-password" minLength={12} maxLength={256}/></label></>}
        {(closing||erasing) && <label>Type {erasing?"ERASE":"CLOSE"} to confirm<input name="confirmation" required pattern={erasing?"ERASE":"CLOSE"} autoComplete="off"/></label>}
      </CommandForm><button className="secondary" onClick={()=>setAction(undefined)}>Cancel</button>
    </section>}
  </div>;
}
