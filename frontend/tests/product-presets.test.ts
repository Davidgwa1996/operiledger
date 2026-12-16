import { amountFromCents } from "../src/api";
import { expect, it } from "vitest";
import { currencies, currencyLabel, multiplyQuantity, presets, standardGroup } from "../src/ProductPresets";
it("offers sensible fuel and agriculture units without assuming bag size",()=>{
  expect(presets.find(p=>p.name==="Petrol")?.units).toEqual(["litres","millilitres"]);
  expect(presets.find(p=>p.name==="Beans")?.units).toContain("bags");
  expect(standardGroup("bags")).toEqual(["bags"]);
  expect(standardGroup("litres")).toContain("millilitres");
});
it("converts measured bags to kilograms exactly",()=>{
  expect(multiplyQuantity("20","50")).toBe("1000");
  expect(multiplyQuantity("3","0.125")).toBe("0.375");
  expect(multiplyQuantity("10","12.5")).toBe("125");
  for(const value of ["0","-1","1e2","NaN","1.1234567"])expect(()=>multiplyQuantity("2",value)).toThrow();
});
it("provides explicit currency codes and names",()=>{
  expect(currencies).toContain("KES");expect(currencies).toContain("TZS");expect(currencyLabel("GBP")).toMatch(/^GBP/);
});

it("formats negative profit previews correctly",()=>{
  expect(amountFromCents(-125n)).toBe("-1.25");
  expect(amountFromCents(-5n)).toBe("-0.05");
});

it("offers editable automotive product suggestions without assuming pack size",()=>{
  expect(presets.find(p=>p.name==="Vulcan 700x")?.units).toContain("pieces");
  expect(presets.find(p=>p.name==="Grease MP3")?.units).toContain("kilograms");
  expect(presets.find(p=>p.name==="Brake Fluid")?.units).toContain("litres");
});
