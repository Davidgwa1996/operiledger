import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { Team } from "../src/Operations";
import type { Member, Session } from "../src/api";

const session: Session = {authenticated:true,membership_id:1,role:"owner",permissions:["employees"],user:{id:1,email:"owner@example.test",name:"Owner"},business:{id:"one",name:"Test",currency:"KES",timezone:"UTC"}};
const staff: Member = {id:2,name:"Departing staff",email:"staff@example.test",role:"employee",status:"approved",permissions:[]};
const founder: Member = {id:1,name:"Founder",email:"owner@example.test",role:"owner",status:"approved",permissions:[]};
const json=(data:unknown)=>new Response(JSON.stringify(data),{headers:{"Content-Type":"application/json"}});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it("confirms removal, preserves the former member, and protects the founder",async()=>{
  let removed=false;
  const fetcher=vi.fn<typeof fetch>((input,init)=>{
    const path=String(input);
    if(path.endsWith("auth/members/2") && init?.method==="POST") {removed=true;return Promise.resolve(json({...staff,status:"revoked"}));}
    if(path.includes("auth/members?")) {const results=path.includes("view=former") ? (removed?[{...staff,status:"revoked"}]:[]) : (removed?[founder]:[founder,staff]);return Promise.resolve(json({results,count:results.length,next_page:null}));}
    return Promise.resolve(json({results:[]}));
  });
  vi.stubGlobal("fetch",fetcher);
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<QueryClientProvider client={client}><Team session={session}/></QueryClientProvider>);
  const user=userEvent.setup();
  await screen.findByText("Departing staff");
  expect(screen.getAllByRole("button",{name:"Remove access"})).toHaveLength(1);
  await user.click(screen.getByRole("button",{name:"Remove access"}));
  await user.click(screen.getByRole("button",{name:"Cancel"}));
  expect(removed).toBe(false);
  await user.click(screen.getByRole("button",{name:"Remove access"}));
  await user.click(screen.getByRole("button",{name:"Confirm remove access"}));
  await waitFor(()=>expect(screen.queryByText("Departing staff")).not.toBeInTheDocument());
  const call=fetcher.mock.calls.find(c=>String(c[0]).endsWith("auth/members/2"));
  expect(JSON.parse(String(call?.[1]?.body))).toEqual({status:"revoked",reason:"Resigned"});
  await user.click(screen.getByRole("button",{name:"Former team members"}));
  expect(await screen.findByText("Departing staff")).toBeInTheDocument();
  expect(screen.queryByRole("button",{name:"Remove access"})).not.toBeInTheDocument();
});
