import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ArrowLeft, ArrowRight, BookOpen, ShieldCheck, Boxes, ChartNoAxesCombined, Wallet, Users, Building2 } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { AcceptInvitation } from "./AcceptInvitation";
import { OwnerSignup } from "./OwnerSignup";
import { api, errorMessage, type AuthState, type Session } from "./api";

export function Brand() {
  return <span className="brand"><span className="brand-symbol"><BookOpen aria-hidden="true" size={21} /></span>OperiLedger</span>;
}

type Fields = {email: string; password: string; code: string; token: string; name: string; recovery_code: string; new_password: string; role: string};
type Mode = "login" | "join" | "recover" | "signup";

function initialMode(): Mode {
  const path=window.location.pathname.replace(/\/$/, "");
  return path==="/register" ? "signup" : path==="/join" ? "join" : path==="/recover-account" ? "recover" : "login";
}

export function Auth({ onLogin }: {onLogin: (session: Session) => void}) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const [inviteToken] = useState(()=>window.location.pathname.replace(/\/$/, "")==="/join" ? new URLSearchParams(window.location.hash.slice(1)).get("invite") ?? "" : "");
  const reduce=useReducedMotion();
  const [challenge, setChallenge] = useState(false);
  const [secret, setSecret] = useState("");
  const [feedback, setFeedback] = useState("");
  const [codes, setCodes] = useState<string[]>([]);
  const [completed, setCompleted] = useState<Session>();
  const {register, handleSubmit, formState: { isSubmitting }, reset} = useForm<Fields>();

  function switchMode(next: Mode) {
    reset(); setMode(next); setChallenge(false); setSecret(""); setFeedback(""); setCodes([]); setCompleted(undefined);
  }
  const submit = handleSubmit(async fields => {
    setFeedback("");
    try {
      if (mode === "join") {
        const result = await api<{recovery_codes?: string[]}>("auth/register", { name: fields.name, token: fields.token.trim(), password: fields.password, role: fields.role });
        switchMode("login");
        setFeedback("Registration submitted. You can sign in after the owner approves your account.");
        setCodes(result.recovery_codes ?? []);
        return;
      }
      if (!z.string().email().safeParse(fields.email.trim()).success) {setFeedback("Enter a valid email address."); return;}
      if (mode === "recover") {
        await api("auth/recover", {email: fields.email, recovery_code: fields.recovery_code, new_password: fields.new_password, ...(fields.code ? {code: fields.code} : {})});
        switchMode("login"); setFeedback("Your password has been changed. Sign in with the new password."); return;
      }
      const result = await api<AuthState & {recovery_codes?: string[]}>("auth/login", { email: fields.email.trim(), password: fields.password, ...(fields.code ? {code: fields.code} : {}) });
      if (result.authenticated) {
        if (result.recovery_codes?.length) {setCodes(result.recovery_codes); setCompleted(result); setSecret("");}
        else onLogin(result);
      } else if (result.mfa_required) {setChallenge(true); setSecret(result.enrollment_secret ?? "");}
    } catch (error) { setFeedback(errorMessage(error)); }
  });

  return <main className="auth-screen ol-entry"><div className="auth-intro ol-intro"><Brand/>
    <motion.div initial={reduce?false:{opacity:0,y:12}} animate={{opacity:1,y:0}} transition={{duration:.35}} className="ol-hero-copy">
      <span className="ol-eyebrow"><span/> YOUR BUSINESS. CONNECTED.</span>
      <h1>Record sales. Track stock.<br/><em>Know your profit.</em></h1><p>See what you sell, what you spend and what money you receive — all in one place.</p>
      <div className="ol-feature-grid">{[{Icon:Boxes,label:"Inventory",detail:"Know what's in stock"},{Icon:ChartNoAxesCombined,label:"Profit",detail:"See what your business earns"},{Icon:Wallet,label:"Payments",detail:"Check money received"},{Icon:Users,label:"Your team",detail:"Give staff the right access"}].map(({Icon,label,detail})=><div key={label}><Icon size={21}/><strong>{label}</strong><small>{detail}</small></div>)}</div>
      <a className="ol-discover" href="/welcome">Explore OperiLedger <ArrowRight size={15}/></a>
    </motion.div><div className="ol-trust"><ShieldCheck size={19}/><span>Role-based access · Traceable financial records</span></div></div>
  <section className="auth-panel ol-auth-panel"><div className="form-card ol-form-card"><a className="ol-auth-home" href="/welcome"><ArrowLeft size={17}/> Back to website</a>
    {inviteToken ? <AcceptInvitation token={inviteToken}/> : mode==="signup" ? <OwnerSignup back={()=>switchMode("login")}/> : <><ShieldCheck className="accent" aria-hidden="true" size={28}/>
    <h2>{codes.length ? "Save your recovery codes" : challenge ? "Verify your identity" : mode === "login" ? "Sign in" : mode === "join" ? "Join your business" : "Recover your account"}</h2>
    {feedback && <p role="status" className="notice">{feedback}</p>}
    {codes.length > 0 ? <><p>Keep these single-use codes in a private place. You will see them once.</p><ul className="recovery-codes">{codes.map(code => <li key={code}><code>{code}</code></li>)}</ul>
      <button onClick={() => {if (completed) onLogin(completed); else setCodes([]);}}>I have saved my codes</button></> :
      <form onSubmit={submit}>
        {mode !== "join" && <label>Email<input type="email" autoComplete="username" required readOnly={challenge} {...register("email")} /></label>}
        {mode === "join" && <><div className="ol-join-choice"><strong>How are you joining?</strong><button type="button" className="secondary" onClick={()=>switchMode("signup")}>Employer / business owner — create a business</button><label>Joining an existing business as<select {...register("role")} defaultValue="employee"><option value="employee">Employee</option><option value="manager">Admin / manager (owner invitation)</option></select></label><p className="ol-help">Ask your business owner for an invitation for this role. You can sign in after they approve your account.</p></div><label>Invitation token<input required autoComplete="off" {...register("token")}/></label><label>Your name<input required autoComplete="name" {...register("name")}/></label></>}
        {mode !== "recover" && <label>Password<input type="password" autoComplete={mode === "join" ? "new-password" : "current-password"} required readOnly={challenge} {...register("password")}/></label>}
        {mode === "recover" && <><label>Recovery code<input required autoComplete="off" {...register("recovery_code")}/></label><label>New password<input type="password" required autoComplete="new-password" {...register("new_password")}/></label></>}
        {secret && <div className="notice">Add this setup key to your authenticator, then enter its code.<code className="token">{secret}</code></div>}
        {(challenge || mode === "recover") && <label>{challenge ? "Authentication code" : "Authentication code (if enrolled)"}<input required={challenge} autoComplete="one-time-code" {...register("code")}/></label>}
        <button disabled={isSubmitting}>{isSubmitting ? "Please wait…" : challenge ? "Verify and sign in" : mode === "login" ? "Sign in" : mode === "join" ? "Request access" : "Recover account"}<ArrowRight size={16}/></button>
      </form>}
    {!codes.length && mode==="login" && !challenge && <div className="ol-new-business"><Building2 size={23}/><div><strong>New to OperiLedger?</strong><p>Employer or business owner? Create your own business account here.</p></div><button type="button" className="secondary" onClick={()=>switchMode("signup")}>Create a business <ArrowRight size={15}/></button></div>}
    {!codes.length && <div className="auth-links">{mode === "login" && !challenge ? <><button className="text-button" onClick={() => switchMode("join")}>Use an invitation</button><button className="text-button" onClick={() => switchMode("recover")}>Recover account</button></> : <button className="text-button" onClick={() => switchMode("login")}>Back to sign in</button>}</div>}
  </> }
  </div></section></main>;
}
