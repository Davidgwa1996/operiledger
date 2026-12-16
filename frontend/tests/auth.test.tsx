import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { Auth } from "../src/Auth";

function json(data:unknown) { return new Response(JSON.stringify(data),{headers:{"Content-Type":"application/json"}}); }
afterEach(()=>{cleanup();vi.unstubAllGlobals();document.cookie="csrftoken=;max-age=0";});

it("sends CSRF proof and waits for MFA before opening the privileged workspace",async()=>{
  document.cookie="csrftoken=test-synthetic-token";
  const session={authenticated:true,role:"owner",permissions:["sales"],membership_id:1,user:{id:1,email:"owner@example.invalid",name:"Owner"},business:{id:"one",name:"Synthetic",currency:"KES",timezone:"UTC"}};
  const fetcher=vi.fn().mockResolvedValueOnce(json({authenticated:false,mfa_required:true})).mockResolvedValueOnce(json(session));
  const login=vi.fn();vi.stubGlobal("fetch",fetcher);render(<Auth onLogin={login}/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Email"),session.user.email);await user.type(screen.getByLabelText("Password"),"synthetic passphrase");
  await user.click(screen.getByRole("button",{name:"Sign in"}));expect(await screen.findByLabelText("Authentication code")).toBeRequired();
  expect(login).not.toHaveBeenCalled();await user.type(screen.getByLabelText("Authentication code"),"123456");
  await user.click(screen.getByRole("button",{name:"Verify and sign in"}));expect(login).toHaveBeenCalledWith(session);
  expect(fetcher.mock.calls[0][1].headers.get("X-CSRFToken")).toBe("test-synthetic-token");
  expect(fetcher.mock.calls[0][1].credentials).toBe("same-origin");
});

it("directs invited staff to their private link without a manual token or role selector",async()=>{
  const login=vi.fn(),fetcher=vi.fn();vi.stubGlobal("fetch",fetcher);render(<Auth onLogin={login}/>);const user=userEvent.setup();
  await user.click(screen.getByRole("button",{name:"Use an invitation"}));
  expect(screen.getByText(/Ask your business owner to send you a private invitation link/)).toBeInTheDocument();
  expect(screen.queryByLabelText("Invitation token")).not.toBeInTheDocument();
  expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  expect(fetcher).not.toHaveBeenCalled();expect(login).not.toHaveBeenCalled();
});

it("opens the hosted owner workspace with email and password only",async()=>{
  const session={authenticated:true,local_password_only:true,role:"owner",permissions:["sales"],membership_id:1,user:{id:1,email:"owner@example.invalid",name:"Owner"},business:{id:"one",name:"Synthetic",currency:"KES",timezone:"UTC"}};
  const fetcher=vi.fn().mockResolvedValueOnce(json(session));
  const login=vi.fn();vi.stubGlobal("fetch",fetcher);render(<Auth onLogin={login}/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Email"),session.user.email);await user.type(screen.getByLabelText("Password"),"synthetic passphrase");
  await user.click(screen.getByRole("button",{name:"Sign in"}));
  expect(login).toHaveBeenCalledWith(session);
  expect(screen.queryByLabelText("Authentication code")).not.toBeInTheDocument();
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).not.toHaveProperty("code");
});
