import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { AcceptInvitation } from "../src/AcceptInvitation";

function json(data:unknown) { return new Response(JSON.stringify(data),{headers:{"Content-Type":"application/json"}}); }
afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState(null,"","/");});
it("verifies the invited email and submits no user-selected role",async()=>{
  const fetcher=vi.fn<typeof fetch>().mockResolvedValueOnce(json({business:"Example Shop",role:"co_owner"})).mockResolvedValueOnce(json({status:"approved",recovery_codes:["fictional-recovery-code"]}));
  vi.stubGlobal("fetch",fetcher);render(<AcceptInvitation token="synthetic-invite"/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Email"),"partner@example.test");
  await user.click(screen.getByRole("button",{name:"Send verification code"}));
  expect(await screen.findByText("Join Example Shop as Co-owner.")).toBeInTheDocument();
  await user.type(screen.getByLabelText("Email verification code"),"123456");
  await user.type(screen.getByLabelText("Password",{exact:true}),"synthetic-password-123");
  await user.type(screen.getByLabelText("Confirm password"),"synthetic-password-123");
  await user.click(screen.getByRole("button",{name:"Accept invitation and create account"}));
  expect(await screen.findByText("fictional-recovery-code")).toBeInTheDocument();
  expect(screen.getByRole("link",{name:"Sign in to your business"})).toHaveAttribute("href","/login");
  expect(JSON.parse(String(fetcher.mock.calls[1][1]?.body))).not.toHaveProperty("role");
});
