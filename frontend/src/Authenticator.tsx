import { useState } from "react";
import { CommandForm } from "./CommandForm";

export function Authenticator({onReplaced}:{onReplaced:(codes:string[])=>void}) {
  const [secret,setSecret]=useState("");
  return <section className="panel narrow"><h2>Replace authenticator</h2>{!secret ?
    <CommandForm<{enrollment_secret:string}> endpoint="auth/authenticator" label="Begin authenticator replacement" noKey onSaved={r=>setSecret(r.enrollment_secret)}>
      <label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
      <label>Current authentication or recovery code<input name="code" required autoComplete="one-time-code"/></label>
    </CommandForm> : <><p>Add this key to your authenticator and confirm its code within five minutes.</p><code className="token">{secret}</code>
    <CommandForm<{recovery_codes:string[]}> endpoint="auth/authenticator" label="Confirm replacement and sign out" noKey onSaved={r=>onReplaced(r.recovery_codes)}>
      <label>New authenticator code<input name="new_code" required autoComplete="one-time-code"/></label>
    </CommandForm></>}</section>;
}
