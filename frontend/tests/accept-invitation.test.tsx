import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { AcceptInvitation } from "../src/AcceptInvitation";

function json(data:unknown,status=200) { return new Response(JSON.stringify(data),{status,headers:{"Content-Type":"application/json"}}); }
const invitation={business:"Example Shop",role:"employee",email:"staff@example.test",invited_by:"Business owner",expires_at:"2030-01-01T00:00:00Z"};
const session={authenticated:true,role:"employee",membership_id:4,permissions:["sales"],user:{id:2,email:invitation.email,name:"Staff"},business:{id:"one",name:invitation.business,currency:"KES",timezone:"UTC"}};
function show(onLogin=vi.fn()) {
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<QueryClientProvider client={client}><AcceptInvitation token="synthetic-invite" onLogin={onLogin}/></QueryClientProvider>);
  return onLogin;
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState(null,"","/");});
it("previews the business and locked role, verifies email and enters the workspace",async()=>{
  const fetcher=vi.fn<typeof fetch>().mockResolvedValueOnce(json(invitation)).mockResolvedValueOnce(json({status:"verification_requested"})).mockResolvedValueOnce(json({status:"approved",recovery_codes:["fictional-recovery-code"],session}));
  vi.stubGlobal("fetch",fetcher);const login=show();const user=userEvent.setup();
  expect(await screen.findByText("Join Example Shop")).toBeInTheDocument();
  expect(screen.getByText("Invited by Business owner")).toBeInTheDocument();
  expect(screen.getByText("Employee")).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledTimes(1);
  await user.click(screen.getByRole("button",{name:"Accept invitation"}));
  expect(screen.getByLabelText("Email address")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("Email address")).toHaveValue(invitation.email);
  expect(screen.queryByLabelText(/invitation token/i)).not.toBeInTheDocument();
  expect(screen.getByRole("button",{name:"Join Example Shop"})).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Full name"),{target:{value:"Staff"}});
  await user.click(screen.getByRole("button",{name:"Verify email"}));
  fireEvent.change(await screen.findByLabelText("Email verification code"),{target:{value:"123456"}});
  fireEvent.change(screen.getByLabelText("Password",{exact:true}),{target:{value:"synthetic-password-123"}});
  fireEvent.change(screen.getByLabelText("Confirm password"),{target:{value:"synthetic-password-123"}});
  await user.click(screen.getByRole("button",{name:"Join Example Shop"}));
  await waitFor(()=>expect(login).toHaveBeenCalledWith(session,["fictional-recovery-code"]));
  const body=JSON.parse(String(fetcher.mock.calls[2][1]?.body));
  expect(body).not.toHaveProperty("role");expect(body).not.toHaveProperty("business");expect(body.open_workspace).toBe(true);
});
it("keeps expired invitations outside registration",async()=>{
  vi.stubGlobal("fetch",vi.fn<typeof fetch>().mockResolvedValue(json({detail:"Invitation unavailable or expired."},400)));
  const login=show();expect(await screen.findByText("Invitation unavailable or expired.")).toBeInTheDocument();
  expect(screen.queryByRole("button",{name:"Accept invitation"})).not.toBeInTheDocument();expect(login).not.toHaveBeenCalled();
});
it("cannot join when verification delivery fails",async()=>{
  vi.stubGlobal("fetch",vi.fn<typeof fetch>().mockResolvedValueOnce(json(invitation)).mockResolvedValueOnce(json({detail:"Email delivery unavailable."},503)));
  const login=show();const user=userEvent.setup();await user.click(await screen.findByRole("button",{name:"Accept invitation"}));
  await user.click(screen.getByRole("button",{name:"Verify email"}));expect(await screen.findByText("Email delivery unavailable.")).toBeInTheDocument();
  expect(screen.getByRole("button",{name:"Join Example Shop"})).toBeDisabled();expect(login).not.toHaveBeenCalled();
});
