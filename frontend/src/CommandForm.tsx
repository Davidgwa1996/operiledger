import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, ApiError, errorMessage, type AuthState } from "./api";

export type FormValues = Record<string, string>;
type Props<T> = {
  label:string; endpoint:string; children?:ReactNode; build?:(values:FormValues,form:FormData)=>object | Promise<object>;
  onSaved?:(result:T)=>void; noKey?:boolean; disabled?:boolean;
};
export function CommandForm<T extends object = {id:string}>({label,endpoint,children,build,onSaved,noKey,disabled}: Props<T>) {
  const previous=useRef<{key?:string;body:object} | null>(null),locked=useRef(false);
  const [busy,setBusy]=useState(false),[unknown,setUnknown]=useState(false),[notice,setNotice]=useState("");
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(locked.current)return;
    const form=event.currentTarget;
    locked.current=true;setBusy(true);setNotice("");
    try {
      if(!previous.current) {
        const original=new FormData(form);
        const values=Object.fromEntries(Array.from(original).filter(([,value])=>typeof value==="string")) as FormValues;
        const payload=build ? await build(values,original):values;
        previous.current={key:noKey ? undefined:crypto.randomUUID(),body:payload};
      }
      const result=await api<T>(endpoint,previous.current.body,previous.current.key);
      previous.current=null;setUnknown(false);
      setNotice("id" in result && typeof result.id==="string" ? "Confirmed · "+result.id:"Confirmed.");
      form.reset();onSaved?.(result);
    } catch(error) {
      if(!previous.current || noKey || (error instanceof ApiError && error.status>=400 && error.status<500)) {
        previous.current=null;setUnknown(false);
      } else setUnknown(true);
      setNotice(errorMessage(error));
    } finally {locked.current=false;setBusy(false);}
  }
  return <form onSubmit={submit}><fieldset disabled={busy || unknown || disabled}>{children}</fieldset>
    <button disabled={busy || disabled}>{busy ? "Checking…" : unknown ? "Retry same submission" : label}</button>{notice && <p className="notice" role="status">{notice}</p>}</form>;
}

export function Amount({name="amount",label="Amount",value}:{name?:string;label?:string;value?:string}) {
  return <label>{label}<input name={name} required inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" defaultValue={value}/></label>;
}

export function Reauth() {
  const session=useQueryClient().getQueryData<AuthState>(["session"]);
  const localPassword=session?.authenticated && session.local_password_only;
  if(session?.authenticated && session.demo_session)return null;
  return <details className="panel"><summary>Confirm identity for privileged changes</summary><CommandForm endpoint="auth/reauth" noKey label="Confirm identity">
    <label>Password<input required type="password" name="password" autoComplete="current-password"/></label>{!localPassword && <label>Authentication code<input required name="code" autoComplete="one-time-code"/></label>}
  </CommandForm></details>;
}
