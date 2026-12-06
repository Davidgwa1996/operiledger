import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { PersonalAccount } from "../src/PersonalAccount";
import type { Session } from "../src/api";

const session:Session={authenticated:true,local_password_only:true,membership_id:1,role:"employee",permissions:["sales"],user:{id:1,name:"Test staff",email:"staff@example.test"},business:{id:"one",name:"Test",currency:"KES",timezone:"UTC"}};
const json=(data:object)=>new Response(JSON.stringify(data),{status:200,headers:{"Content-Type":"application/json"}});
function mount(s:Session){
  const cache=new QueryClient({defaultOptions:{queries:{retry:false}}});
  const closed=vi.fn();
  const fetcher=vi.fn<typeof fetch>().mockImplementation(async(_url,init)=>init?.method==="POST"?json({status:"account_closed",authenticated:false}):json({name:s.user.name,email:s.user.email,role:s.role,business:s.business.name,status:"approved",closure_requested_at:null,erasure_requested_at:null}));
  vi.stubGlobal("fetch",fetcher);
  render(<QueryClientProvider client={cache}><PersonalAccount session={s} onClosed={closed}/></QueryClientProvider>);
  return {closed,fetcher};
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it("staff closure requires confirmation and sends only the user's own credentials",async()=>{
  const {closed,fetcher}=mount(session),user=userEvent.setup();
  await user.click(screen.getByRole("button",{name:"Close my account"}));
  await user.type(screen.getByLabelText("Current password"),"synthetic-test-password");
  await user.type(screen.getByLabelText("Type CLOSE to confirm"),"CLOSE");
  await user.click(screen.getByRole("button",{name:"Confirm permanent closure"}));
  await waitFor(()=>expect(closed).toHaveBeenCalledOnce());
  const call=fetcher.mock.calls.find(c=>c[1]?.method==="POST");
  expect(JSON.parse(String(call?.[1]?.body))).toEqual({action:"close_account",password:"synthetic-test-password",confirmation:"CLOSE"});
});
it("original owner can request review but cannot directly close the business",async()=>{
  mount({...session,role:"owner",local_password_only:false});
  expect(screen.queryByRole("button",{name:"Close my account"})).not.toBeInTheDocument();
  await userEvent.setup().click(screen.getByRole("button",{name:"Request account closure"}));
  expect(screen.getByLabelText("Authenticator or recovery code")).toBeRequired();
  expect(screen.getByRole("button",{name:"Submit closure request"})).toBeInTheDocument();
});
