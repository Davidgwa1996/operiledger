import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { Inventory } from "../src/Operations";
import type { Product, Session } from "../src/api";

const session: Session = {authenticated:true,membership_id:1,role:"owner",permissions:["inventory","sales"],user:{id:1,email:"owner@example.test",name:"Owner"},business:{id:"one",name:"Test",currency:"KES",timezone:"UTC"}};
const product: Product = {id:"one",name:"Beans",sku:"B",unit:"kilograms",price:"100.0000",price_version:1,tracks_stock:true,quantity_precision:3,available:"0"};
function mount(s:Session, p=product) {
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
  const refresh=vi.fn(async()=>{});
  render(<QueryClientProvider client={client}><Inventory session={s} products={[p]} refresh={refresh}/></QueryClientProvider>);
  return refresh;
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it("shows inventory but no management actions to an employee",()=>{
  mount({...session,role:"employee",permissions:["sales"]});
  expect(screen.getByText("Beans")).toBeInTheDocument();
  expect(screen.queryByRole("button",{name:"Edit"})).not.toBeInTheDocument();
  expect(screen.queryByRole("button",{name:"Remove"})).not.toBeInTheDocument();
  expect(screen.queryByRole("button",{name:"Add product"})).not.toBeInTheDocument();
});
it("allows a permitted owner to edit product metadata without changing quantities",async()=>{
  const fetcher=vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({...product,name:"Red beans"}),{status:201,headers:{"Content-Type":"application/json"}}));
  vi.stubGlobal("fetch",fetcher);
  const refresh=mount(session),user=userEvent.setup();
  await user.click(screen.getByRole("button",{name:"Edit"}));
  const name=screen.getByLabelText("Product name");await user.clear(name);await user.type(name,"Red beans");
  await user.click(screen.getByRole("button",{name:"Save changes"}));
  await waitFor(()=>expect(refresh).toHaveBeenCalled());
  const call=fetcher.mock.calls.find(c=>String(c[0]).includes("catalog/update/"));
  expect(JSON.parse(String(call?.[1]?.body))).toEqual({product_id:"one",name:"Red beans",barcode:"",reorder_threshold:null});
});
it("blocks removal while stock remains and offers a documented adjustment",async()=>{
  const fetcher=vi.fn();vi.stubGlobal("fetch",fetcher);
  mount(session,{...product,available:"4"});
  await userEvent.setup().click(screen.getByRole("button",{name:"Remove"}));
  expect(screen.getByText(/There is still stock/)).toBeInTheDocument();
  expect(screen.queryByRole("button",{name:"Confirm removal"})).not.toBeInTheDocument();
  expect(fetcher).not.toHaveBeenCalled();
});
it("filters out of stock products without offering employee management controls",async()=>{
  mount({...session,role:"employee",permissions:["sales"]});
  const user=userEvent.setup();
  await user.click(screen.getByRole("button",{name:/Out of stock/}));
  expect(screen.getByText("Beans")).toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:/Low stock/}));
  expect(screen.getByText("No matching products.")).toBeInTheDocument();
});
