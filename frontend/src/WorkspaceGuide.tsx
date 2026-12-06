import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, Volume2 } from "lucide-react";
import type { Session } from "./api";

const steps = [
  {path:"/sale",grant:"sales",en:"Make a sale",sw:"Rekodi mauzo",body:"Choose a product, enter the quantity, choose how the customer paid, then confirm. The system calculates the total and deducts stock.",bodySw:"Chagua bidhaa, weka kiasi, chagua njia ya malipo, kisha thibitisha. Mfumo huhesabu jumla na kupunguza bidhaa zilizopo."},
  {path:"/inventory",grant:null,en:"Check stock",sw:"Angalia bidhaa zilizopo",body:"Search for a product to see its price and available quantity. Authorised managers can add stock or edit products.",bodySw:"Tafuta bidhaa ili kuona bei na kiasi kilichopo. Wasimamizi walioidhinishwa wanaweza kuongeza au kuhariri bidhaa."},
  {path:"/expenses",grant:"claims",en:"Record a business cost",sw:"Rekodi gharama ya biashara",body:"Choose an expense category, enter the amount and add the evidence if required. Managers review claims before posting them.",bodySw:"Chagua aina ya gharama, weka kiasi na ongeza ushahidi ukihitajika. Wasimamizi hukagua maombi kabla ya kuyarekodi."},
  {path:"/reports",grant:"reports",en:"See business results",sw:"Angalia matokeo ya biashara",body:"Select a reporting period. Sales, cost of goods sold and operating profit are calculated automatically from posted records.",bodySw:"Chagua kipindi cha ripoti. Mauzo, gharama ya bidhaa zilizouzwa na faida ya uendeshaji huhesabiwa kiotomatiki."},
  {path:"/team",grant:"employees",en:"Manage your team",sw:"Simamia wafanyakazi",body:"Invite a person with the correct role. Review access and remove it when someone leaves. Previous financial records are preserved.",bodySw:"Mwalike mtu kwa jukumu linalofaa. Kagua ruhusa na uondoe ufikiaji anapoondoka. Rekodi za fedha za awali zinahifadhiwa."},
];
export function WorkspaceGuide({session}:{session:Session}) {
  const [sw,setSw]=useState(false);
  const [message,setMessage]=useState("");
  useEffect(()=>()=>{if("speechSynthesis" in window)window.speechSynthesis.cancel();},[]);
  function read(text:string) {
    if(!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)){setMessage(sw?"Sauti haipatikani.":"Read-aloud is unavailable on this device.");return;}
    const language=sw?"sw":"en";
    const voice=window.speechSynthesis.getVoices().find(v=>v.localService && v.lang.toLowerCase().startsWith(language));
    if(!voice){setMessage(sw?"Sauti ya Kiswahili haipatikani kwenye kifaa hiki.":"No matching offline voice is available. Enable a local system voice to read aloud.");return;}
    const utterance=new SpeechSynthesisUtterance(text);utterance.voice=voice;utterance.lang=voice.lang;utterance.rate=.9;
    utterance.onerror=()=>setMessage(sw?"Sauti haikuweza kusomwa.":"The device could not read the guide aloud.");
    window.speechSynthesis.cancel();window.speechSynthesis.speak(utterance);setMessage("");
  }
  return <section className="panel ol-guide" lang={sw?"sw":"en"}><div className="panel-heading"><div><h2><BookOpen size={22}/> {sw?"Mwongozo wa haraka":"Quick start guide"}</h2><p>{sw?"Chagua kazi unayotaka kufanya.":"Choose a task to learn how to use your workspace."}</p></div><div className="actions"><button className="secondary" aria-pressed={!sw} onClick={()=>{setSw(false);setMessage("");}}>English</button><button className="secondary" aria-pressed={sw} onClick={()=>{setSw(true);setMessage("");}}>Kiswahili</button></div></div>
    <p className="ol-help">{sw?"Mwongozo huu pekee ndio una tafsiri; sehemu nyingine za programu bado ni za Kiingereza.":"The guide is bilingual. The rest of the application currently uses English."}</p>
    {message && <p role="status">{message}</p>}
    <div className="ol-guide-grid">{steps.filter(s=>!s.grant||session.permissions.includes(s.grant)).map((step,index)=><article key={step.path} className="ol-guide-step"><span className="ol-guide-number">{index+1}</span><h3>{sw?step.sw:step.en}</h3><p>{sw?step.bodySw:step.body}</p><div className="actions"><Link className="inline-link" to={step.path}>{sw?"Fungua":"Open"}</Link><button className="secondary" onClick={()=>read(sw?step.bodySw:step.body)}><Volume2 size={16}/>{sw?"Sikiliza":"Listen"}</button></div></article>)}</div>
  </section>;
}
