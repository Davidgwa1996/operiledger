export const units = ["litres","millilitres","kilograms","grams","tonnes","bags","boxes","cartons","pieces","units","metres","hours","sessions"] as const;
export const presets = [
  {name:"Petrol",group:"Fuel",units:["litres","millilitres"]},
  {name:"Diesel",group:"Fuel",units:["litres","millilitres"]},
  {name:"Kerosene",group:"Fuel",units:["litres","millilitres"]},
  {name:"Cooking oil",group:"Food",units:["litres","millilitres"]},
  {name:"Beans",group:"Food & agriculture",units:["kilograms","bags","grams","tonnes"]},
  {name:"Maize",group:"Food & agriculture",units:["kilograms","bags","tonnes"]},
  {name:"Rice",group:"Food & agriculture",units:["kilograms","bags","grams"]},
  {name:"Sugar",group:"Food & agriculture",units:["kilograms","bags","grams"]},
  {name:"Flour",group:"Food & agriculture",units:["kilograms","bags","grams"]},
  {name:"Milk",group:"Food",units:["litres","millilitres","cartons"]},
  {name:"Water",group:"Food",units:["litres","millilitres","cartons"]},
  {name:"Cement",group:"Hardware",units:["bags","kilograms","tonnes"]},
  {name:"Timber",group:"Hardware",units:["metres","pieces"]},
  {name:"Phone",group:"Retail",units:["pieces","units","boxes"]},
  {name:"Clothing",group:"Retail",units:["pieces","units","boxes"]},
  {name:"Service",group:"Services",units:["hours","sessions","units"]},
];
export const currencies = ["KES","GBP","USD","EUR","ZAR","CAD","AUD","NGN","GHS","TZS","INR"];
export function currencyLabel(code:string) {
  try {return `${code} — ${new Intl.DisplayNames(["en"],{type:"currency"}).of(code) ?? code}`;} catch {return code;}
}
// Exact decimal multiplication; the authoritative backend still validates the resulting quantity.
export function multiplyQuantity(count:string, weight:string) {
  const parts=(value:string)=>{
    if(!/^\d{1,12}(?:\.\d{1,6})?$/.test(value)) throw Error("Enter a positive number with up to six decimal places.");
    const [whole,fraction=""]=value.split(".");
    const n=BigInt(whole+fraction);if(n<=0n) throw Error("Quantity and weight must be greater than zero.");
    return {n,scale:fraction.length};
  };
  const a=parts(count),b=parts(weight),scale=a.scale+b.scale;
  const digits=(a.n*b.n).toString().padStart(scale+1,"0");
  if(!scale)return digits;
  const frac=digits.slice(-scale).replace(/0+$/,"");
  return digits.slice(0,-scale)+(frac?"."+frac:"");
}
export function standardGroup(unit:string) {
  const u=unit.toLowerCase();
  if(["litres","millilitres"].includes(u))return ["litres","millilitres"];
  if(["kilograms","grams","tonnes"].includes(u))return ["kilograms","grams","tonnes"];
  return [u];
}
