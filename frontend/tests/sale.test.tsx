import { useState } from "react";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { SaleForm, type Pending } from "../src/SaleForm";
import { centsPreview, money, type Product, type Session } from "../src/api";

const session:Session={authenticated:true,membership_id:7,role:"employee",permissions:["sales","claims"],user:{id:1,name:"Synthetic clerk",email:"clerk@example.invalid"},business:{id:"b",name:"Synthetic business",timezone:"Africa/Nairobi",currency:"KES"}};
const product:Product={id:"3c64808e-d326-4aad-87e4-4c5ed33c8af5",name:"Fuel",sku:"FUEL",unit:"litres",price:"180.0000",price_version:3,tracks_stock:true,available:"100.000",quantity_precision:3};
const sale={id:"59112058-b563-4e44-b6b6-97d668a470fa",currency:"KES",total:"1800.00",business_date:"2026-12-04",created_at:"2026-12-04T10:00:00Z",items:[{product_id:product.id,name:"Fuel",unit:"litres",quantity:"10.000",price:"180.0000",total:"1800.00"}],payments:[{method:"cash",amount:"1800.00",reference:"",status:"reported"}]};
const response=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json"}});
function Form({online=true,initial,replaceSaleId}:{online?:boolean;initial?:Pending;replaceSaleId?:string}) {
  const [pending,setPending]=useState<Pending | undefined>(initial);
  return <SaleForm session={session} products={[product]} pending={pending} onPending={setPending} onRefresh={async()=>{}} online={online} replaceSaleId={replaceSaleId}/>;
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();});

it("previews decimals with currency rounding and preserves large totals as strings",()=>{
  expect(centsPreview("1","0.0050")).toBe(1n);
  expect(centsPreview("0.005","180.0000")).toBe(90n);
  expect(centsPreview("Infinity","1")).toBeUndefined();
  expect(centsPreview("1.0000001","1")).toBeUndefined();
  expect(money("999999999999999999.12","KES")).toBe("KES 999,999,999,999,999,999.12");
});

it("automatically selects a sole product and blocks offline confirmation",async()=>{
  const fetcher=vi.fn();vi.stubGlobal("fetch",fetcher);
  render(<Form online={false}/>);const user=userEvent.setup();
  expect(screen.getByLabelText("Product")).toHaveValue(product.id);
  await user.type(screen.getByLabelText("Quantity"),"10");
  expect(screen.getByText("KES 1,800.00")).toBeInTheDocument();
  expect(screen.getByRole("button",{name:"Confirm sale"})).toBeDisabled();
  expect(fetcher).not.toHaveBeenCalled();
});

it("checks status after a lost response and displays the committed receipt without posting again",async()=>{
  const fetcher=vi.fn().mockRejectedValueOnce(new TypeError("Network unavailable")).mockResolvedValueOnce(response(sale));
  vi.stubGlobal("fetch",fetcher);render(<Form/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Quantity"),"10");await user.click(screen.getByRole("button",{name:"Confirm sale"}));
  expect(screen.queryByText("Confirmed sale")).not.toBeInTheDocument();
  await user.click(await screen.findByRole("button",{name:/Check status and retry/}));
  expect(await screen.findByText("Confirmed sale")).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledTimes(2);
  const [postUrl,init]=fetcher.mock.calls[0];
  expect(postUrl).toBe("/api/v1/sales/");
  const key=init.headers.get("Idempotency-Key");
  expect(key).toBeTruthy();expect(fetcher.mock.calls[1][0]).toBe("/api/v1/sales/status/"+key+"/");
  expect(init.cache).toBe("no-store");
  expect(JSON.parse(init.body)).toEqual({items:[{product_id:product.id,quantity:"10",price_version:3}],payments:[{method:"cash",amount:"1800.00",reference:""}]});
});

it("after an unknown status resends the identical payload and key",async()=>{
  const fetcher=vi.fn().mockRejectedValueOnce(new TypeError("lost")).mockResolvedValueOnce(response({detail:"Unknown"},404)).mockResolvedValueOnce(response(sale,201));
  vi.stubGlobal("fetch",fetcher);render(<Form/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Quantity"),"10");await user.click(screen.getByRole("button",{name:"Confirm sale"}));
  await user.click(await screen.findByRole("button",{name:/Check status and retry/}));
  await waitFor(()=>expect(screen.getByText("Confirmed sale")).toBeInTheDocument());
  const first=fetcher.mock.calls[0][1],last=fetcher.mock.calls[2][1];expect(last.headers.get("Idempotency-Key")).toBe(first.headers.get("Idempotency-Key"));expect(last.body).toBe(first.body);
});

it("requires a new confirmation after a stale price conflict",async()=>{
  const fetcher=vi.fn().mockResolvedValueOnce(response({detail:"Price changed. Refresh and confirm the new price."},409));
  vi.stubGlobal("fetch",fetcher);render(<Form/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Quantity"),"10");await user.click(screen.getByRole("button",{name:"Confirm sale"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("Price changed");
  expect(screen.queryByText("Confirmed sale")).not.toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("never resubmits an unremembered financial payload after a reload",async()=>{
  const fetcher=vi.fn().mockResolvedValue(response({detail:"Unknown"},404));
  vi.stubGlobal("fetch",fetcher);render(<Form initial={{key:"8fcba203-4527-4855-8b55-43a68eaf65af"}}/>);
  await userEvent.setup().click(screen.getByRole("button",{name:"Check status"}));
  expect(await screen.findByText(/No confirmed sale was found/)).toBeInTheDocument();
  expect(fetcher.mock.calls.every(call=>call[1].method==="GET")).toBe(true);
});

it("retries a linked replacement with the original reason, payload and key after a lost response",async()=>{
  const fetcher=vi.fn().mockRejectedValueOnce(new TypeError("lost")).mockResolvedValueOnce(response({replacement_id:"new-receipt"}));
  vi.stubGlobal("fetch",fetcher);render(<Form replaceSaleId={sale.id}/>);const user=userEvent.setup();
  await user.type(screen.getByLabelText("Quantity"),"1");
  await user.type(screen.getByLabelText("Reason for replacement"),"Wrong item");
  await user.click(screen.getByRole("checkbox"));
  await user.click(screen.getByRole("button",{name:"Confirm replacement sale"}));
  await user.click(await screen.findByRole("button",{name:"Retry same correction"}));
  expect(await screen.findByRole("status")).toHaveTextContent("new-receipt");
  const [first,second]=fetcher.mock.calls;
  expect(first[0]).toBe("/api/v1/sale-voids/");expect(second[0]).toBe(first[0]);
  expect(JSON.parse(first[1].body)).toMatchObject({sale_id:sale.id,kind:"wrong_product",stock_status:"never_delivered",reason:"Wrong item"});
  expect(second[1].headers.get("Idempotency-Key")).toBe(first[1].headers.get("Idempotency-Key"));
  expect(second[1].body).toBe(first[1].body);
});
