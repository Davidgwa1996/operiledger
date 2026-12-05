import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { ExpenseClassification, suggestedCategory } from "../src/ExpenseClassification";

const categories = [
  {id:"rent", name:"Rent", treatment:"operating_expense"},
  {id:"water", name:"Water", treatment:"operating_expense"},
  {id:"custom", name:"Crop inspection", treatment:"operating_expense"},
  {id:"inbound", name:"Inbound transport", treatment:"inventory_acquisition"},
];

it("suggests only one eligible category and lets the employee confirm it", async () => {
  expect(suggestedCategory("Rent and water bill",categories)).toBeUndefined();
  expect(suggestedCategory("Different supplier",categories)).toBeUndefined();
  expect(suggestedCategory("Inbound transport",categories)).toBeUndefined();
  expect(suggestedCategory("Weekly crop inspection",categories)?.id).toBe("custom");
  const user = userEvent.setup();
  render(<ExpenseClassification categories={categories}/>);
  await user.type(screen.getByRole("textbox", {name:"Description"}), "Monthly lease");
  const select = screen.getByRole("combobox");
  expect(select).toHaveValue("");
  await user.click(screen.getByRole("button", {name:/Use suggested category/}));
  expect(select).toHaveValue("rent");
});
