import { useRef, useState } from "react";

type Category = {id: string; name: string; treatment: string};
const terms: Record<string, string[]> = {
  Rent: ["lease", "rent"], Electricity: ["electricity", "power bill"], Water: ["water bill"],
  Telephone: ["phone", "airtime"], Maintenance: ["maintenance", "servicing"],
  Insurance: ["insurance", "premium"], Salaries: ["salary", "salaries"], Wages: ["wages"],
  Cleaning: ["cleaning", "detergent"], Internet: ["broadband", "internet"],
};
const words = (value: string) => " " + value.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim() + " ";

export function suggestedCategory(description: string, categories: Category[]) {
  const text = words(description);
  const matches = categories.filter(category => category.treatment !== "inventory_acquisition" &&
    [category.name, ...(terms[category.name] ?? [])].some(term => text.includes(words(term))));
  return matches.length === 1 ? matches[0] : undefined;
}

export function ExpenseClassification({categories}: {categories: Category[]}) {
  const select = useRef<HTMLSelectElement>(null);
  const [suggestion, setSuggestion] = useState<Category>();
  return <>
    <label>Description<input required name="description" maxLength={350} onChange={event => {
      setSuggestion(select.current?.value ? undefined : suggestedCategory(event.target.value, categories));
    }}/></label>
    <label>Category<select required defaultValue="" name="category_id" ref={select} onChange={()=>setSuggestion(undefined)}>
      <option value="" disabled>Choose category</option>
      {categories.filter(c=>c.treatment!=="inventory_acquisition").map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
    </select></label>
    {suggestion && <button type="button" className="secondary" onClick={()=>{
      if (select.current) select.current.value = suggestion.id;
      setSuggestion(undefined);
    }}>Use suggested category · {suggestion.name}</button>}
  </>;
}
