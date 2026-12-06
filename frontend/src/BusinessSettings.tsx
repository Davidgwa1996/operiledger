import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, errorMessage, scope, type Session } from './api'
import { CommandForm, Reauth } from './CommandForm'
import { currencyLabel } from './ProductPresets'

type Profile = {name:string;category:string;currency:string;timezone:string;currency_locked:boolean;currencies:string[];
  locations:string[];has_logo:boolean;operating_hours:Record<string,[string,string]>}
const days=['Mon','Tue','Wed','Thu','Fri','Sat','Sun']

export default function BusinessSettings({session}:{session:Session}) {
  const cache=useQueryClient()
  const [revision, setRevision]=useState(0)
  const profile=useQuery({queryKey:['business-profile',...scope(session)], queryFn:({signal})=>api<Profile>('business/profile/',undefined,undefined,signal)})
  const threshold=useQuery({queryKey:['notice-thresholds',...scope(session)], queryFn:({signal})=>api<{large_sale_threshold:string|null}>('notifications/thresholds/',undefined,undefined,signal)})
  async function refresh() {
    await Promise.all([profile.refetch(),threshold.refetch(),cache.invalidateQueries({queryKey:['session']})])
    setRevision(v=>v+1)
  }
  if(profile.error) return <p role="alert">{errorMessage(profile.error)}</p>
  const p=profile.data
  if(!p) return <p role="status">Loading business settings…</p>
  return <><Reauth/><section className="panel narrow"><h2>Business profile</h2>
    <CommandForm key={revision} endpoint="business/profile/" label="Save business profile" onSaved={()=>void refresh()} build={values=>{
      const hours:Record<string,string[]>={}
      for(const day of days) {
        const open=values[day+'-opens'], close=values[day+'-closes']
        if(!open && !close) continue
        if(!open || !close) throw Error('Enter opening and closing times for '+day+'.')
        hours[day]=[open,close]
      }
      return {name:values.name, category:values.category, timezone:values.timezone,currency:values.currency??p.currency,operating_hours:hours}
    }}>
      <label>Business name<input name="name" required maxLength={160} defaultValue={p.name}/></label>
      <label>Business category<input name="category" maxLength={100} defaultValue={p.category}/></label>
      <label>Currency<select name="currency" defaultValue={p.currency} disabled={p.currency_locked || session.role!=='owner'}>{p.currencies.map(c=><option key={c} value={c}>{currencyLabel(c)}</option>)}</select></label>
      {p.currency_locked && <p>Posted financial records lock the reporting currency. Existing product prices also lock it; amounts cannot simply be relabelled in another currency.</p>}
      <p className="ol-help">Choose your reporting currency before adding products, recording stock or sales. A currency change is not a money conversion.</p><label>Business timezone<input name="timezone" required defaultValue={p.timezone} list="timezones"/></label>
      <datalist id="timezones">{['Africa/Nairobi','Africa/Johannesburg','Europe/London','America/New_York','Asia/Kolkata','UTC'].map(z=><option value={z} key={z}/>)}</datalist>
      <details><summary>Weekly operating hours</summary><p>Leave both times empty on closed days. Closing at or before opening ends the shift the next day.</p>
        {days.map(d=><div className="actions" key={d}><label>{d} opens<input type="time" name={d+'-opens'} defaultValue={p.operating_hours[d]?.[0]}/></label>
          <label>{d} closes<input type="time" name={d+'-closes'} defaultValue={p.operating_hours[d]?.[1]}/></label></div>)}</details>
    </CommandForm></section>
    <section className="panel narrow"><h2>Business logo</h2>{p.has_logo && <img width="100" alt={p.name+' logo'} src={'/api/v1/business/logo/?v='+revision}/>}
      <CommandForm endpoint="business/logo/" label="Save logo" build={(_,form)=>{const file=form.get('file');if(!(file instanceof File)||file.size===0||file.size>2097152)throw Error('Choose an image of up to 2 MiB.');return form}} onSaved={()=>void refresh()}>
        <label>Logo image (JPEG or PNG, up to 2 MiB)<input type="file" name="file" required accept="image/png,image/jpeg"/></label></CommandForm></section>
    <section className="panel narrow"><h2>Business locations</h2><ul>{p.locations.map(n=><li key={n}>{n}</li>)}</ul>
      <CommandForm endpoint="business/locations/" label="Add location" onSaved={()=>void refresh()}><label>Location name<input name="name" required maxLength={120}/></label></CommandForm></section>
    <section className="panel narrow"><h2>Large-sale alert threshold</h2>
      <p>Sales at or above this amount notify authorised managers. Leave empty to disable.</p>
      <CommandForm key={String(threshold.data?.large_sale_threshold ?? '')} noKey endpoint="notifications/thresholds/" label="Save threshold" build={v=>({large_sale_threshold:v.large_sale_threshold.trim() ? v.large_sale_threshold.trim() : null})} onSaved={()=>void refresh()}>
        <label>Amount ({p.currency})<input name="large_sale_threshold" inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" defaultValue={threshold.data?.large_sale_threshold ?? ''}/></label></CommandForm></section></>
}
