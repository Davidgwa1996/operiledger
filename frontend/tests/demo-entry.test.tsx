import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { DemoEntry } from "../src/DemoEntry";

afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState(null,"","/");});

it("lets a tester choose employee and enter immediately without email or password",async()=>{
  const session={authenticated:true,demo_session:true,role:"employee",permissions:["sales"],membership_id:2,user:{id:2,name:"Alex",email:"guest@example.invalid"},business:{id:"demo",name:"Sample · TEST",currency:"KES",timezone:"Africa/Nairobi"}};
  const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify(session),{headers:{"Content-Type":"application/json"}}));
  vi.stubGlobal("fetch",fetcher);
  const login=vi.fn(),user=userEvent.setup();
  render(<DemoEntry onLogin={login}/>);
  await user.click(screen.getByRole("radio",{name:/Employee/}));
  await user.type(screen.getByLabelText("Your test name"),"Alex");
  expect(screen.queryByLabelText(/password/i)).not.toBeInTheDocument();
  expect(screen.queryByLabelText(/email/i)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Join now"}));
  expect(login).toHaveBeenCalledWith(session);
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({name:"Alex",role:"employee",business_name:"Sample fuel & retail"});
},10000);

it("shows the test business from a shared link and disallows owner selection",async()=>{
  window.history.replaceState(null,"","/join#demo=example-test-link");
  vi.stubGlobal("fetch",vi.fn().mockResolvedValue(new Response(JSON.stringify({business:"Sample Fuel · TEST",owner:"Demo owner"}),{headers:{"Content-Type":"application/json"}})));
  render(<DemoEntry onLogin={vi.fn()}/>);
  expect(await screen.findByRole("heading",{name:"Sample Fuel · TEST"})).toBeInTheDocument();
  expect(screen.queryByRole("radio",{name:/Business owner/})).not.toBeInTheDocument();
},10000);
