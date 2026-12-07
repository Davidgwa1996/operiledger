import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, it, vi } from "vitest";
import { OwnerSignup } from "../src/OwnerSignup";

function json(data:unknown) {return new Response(JSON.stringify(data), {headers:{"Content-Type":"application/json"}});}
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
// Bulk form setup is not a keyboard-behaviour test. Keep actual clicks and
// verification-code typing awaited, without dozens of synthetic key timers.
function fill(label: string, value: string) {
  const field = screen.getByLabelText(label, {exact:true});
  fireEvent.change(field, {target:{value}});
  expect(field).toHaveValue(value);
}
function mount(back=vi.fn()) {
  const query=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<QueryClientProvider client={query}><OwnerSignup back={back}/></QueryClientProvider>);
}
it("keeps closed production registration unavailable",async()=>{
  vi.stubGlobal("fetch",vi.fn().mockResolvedValue(json({mode:"disabled"})));
  mount();expect(await screen.findByText(/registration is currently closed/)).toBeInTheDocument();
  expect(screen.queryByLabelText("Email address")).not.toBeInTheDocument();
});
it("verifies email before requesting credentials and saves recovery codes",async()=>{
  const fetcher=vi.fn().mockResolvedValueOnce(json({mode:"local"})).mockResolvedValueOnce(json({status:"verification_requested"})).mockResolvedValueOnce(json({enrollment_secret:"SYNTHETICKEY"})).mockResolvedValueOnce(json({status:"created",recovery_codes:["synthetic-recovery"]}));
  vi.stubGlobal("fetch",fetcher);const back=vi.fn();mount(back);const user=userEvent.setup();
  await screen.findByLabelText("Email address");
  fill("Email address","owner@example.test");
  await user.click(screen.getByRole("button",{name:"Continue"}));
  expect(await screen.findByLabelText("Verification code")).toBeInTheDocument();
  expect(screen.queryByLabelText("Password",{exact:true})).not.toBeInTheDocument();
  expect(fetcher.mock.calls[1][0]).toBe("/api/v1/auth/owner-signup/start");
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({email:"owner@example.test"});
  expect(await screen.findByText(/Local preview only/)).toBeInTheDocument();
  fill("Verification code","signed-proof");
  await user.click(screen.getByRole("button",{name:"Verify email"}));
  await screen.findByLabelText("Full name");
  fill("Full name","Test Owner");
  fill("Business name","Test Shop");
  fill("Password","synthetic password 123");
  fill("Confirm password","synthetic password 123");
  fill("Authenticator code","123456");
  await user.click(screen.getByRole("button",{name:"Create secure business"}));
  expect(await screen.findByText("synthetic-recovery")).toBeInTheDocument();
  expect(JSON.parse(fetcher.mock.calls[3][1].body)).toMatchObject({email:"owner@example.test",token:"signed-proof",business_name:"Test Shop"});
  await user.click(screen.getByRole("button",{name:/I have saved my codes/}));expect(back).toHaveBeenCalledOnce();
});

it("accepts a six-digit email code and can request a replacement",async()=>{
  const fetcher=vi.fn().mockResolvedValueOnce(json({mode:"email"})).mockResolvedValueOnce(json({status:"verification_requested"})).mockResolvedValueOnce(json({status:"verification_requested"})).mockResolvedValueOnce(json({enrollment_secret:"SYNTHETICKEY"}));
  vi.stubGlobal("fetch",fetcher);mount();const user=userEvent.setup();
  await screen.findByLabelText("Email address");
  fill("Email address","owner@example.test");
  await user.click(screen.getByRole("button",{name:"Continue"}));
  expect(await screen.findByLabelText("Verification code")).toBeInTheDocument();
  expect(screen.queryByLabelText("Password",{exact:true})).not.toBeInTheDocument();
  expect(fetcher.mock.calls[1][0]).toBe("/api/v1/auth/owner-signup/start");
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({email:"owner@example.test"});
  await user.type(await screen.findByLabelText("Verification code"),"123456");
  await user.click(screen.getByRole("button",{name:"Send a new code"}));
  expect(await screen.findByText(/A new code was requested/)).toBeInTheDocument();
  expect(screen.getByLabelText("Verification code")).toHaveValue("");
  await user.type(screen.getByLabelText("Verification code"),"654321");
  await user.click(screen.getByRole("button",{name:"Verify email"}));
  expect(await screen.findByLabelText("Full name")).toBeInTheDocument();
  expect(JSON.parse(fetcher.mock.calls[3][1].body)).toMatchObject({email:"owner@example.test",token:"654321"});
});

it("keeps email proof but omits authenticator setup in password-only mode",async()=>{
  const fetcher=vi.fn().mockResolvedValueOnce(json({mode:"email",local_password_only:true})).mockResolvedValueOnce(json({status:"verification_requested"})).mockResolvedValueOnce(json({local_password_only:true})).mockResolvedValueOnce(json({status:"created",recovery_codes:["synthetic-local-recovery"]}));
  vi.stubGlobal("fetch",fetcher);mount();const user=userEvent.setup();
  await screen.findByLabelText("Email address");
  fill("Email address","owner@example.test");
  await user.click(screen.getByRole("button",{name:"Continue"}));
  expect(await screen.findByLabelText("Verification code")).toBeInTheDocument();
  expect(screen.queryByLabelText("Password",{exact:true})).not.toBeInTheDocument();
  expect(fetcher.mock.calls[1][0]).toBe("/api/v1/auth/owner-signup/start");
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({email:"owner@example.test"});
  await user.type(await screen.findByLabelText("Verification code"),"123456");
  await user.click(screen.getByRole("button",{name:"Verify email"}));
  await screen.findByLabelText("Full name");
  fill("Full name","Test Owner");
  fill("Business name","Test Shop");
  fill("Password","synthetic password 123");
  fill("Confirm password","synthetic password 123");
  expect(screen.queryByLabelText("Authenticator code")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Create secure business"}));
  expect(await screen.findByText("synthetic-local-recovery")).toBeInTheDocument();
  expect(JSON.parse(fetcher.mock.calls[3][1].body)).not.toHaveProperty("code");
});
