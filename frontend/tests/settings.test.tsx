import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import BusinessSettings from "../src/BusinessSettings";
import { Receipt } from "../src/SaleForm";
import type { Sale, Session } from "../src/api";

const session: Session = {
  authenticated: true,
  membership_id: 1,
  role: "owner",
  permissions: ["settings"],
  user: { id: 1, email: "owner@example.invalid", name: "Owner" },
  business: { id: "b1", name: "Operi Fuel", currency: "KES", timezone: "Africa/Nairobi", has_logo: true },
};

const json = (data: unknown) => new Response(JSON.stringify(data), { headers: { "Content-Type": "application/json" } });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  document.cookie = "csrftoken=;max-age=0";
});

it("renders locked currency notice and saves large-sale threshold", async () => {
  document.cookie = "csrftoken=tok";
  const fetcher = vi.fn<typeof fetch>(input => {
    const url = String(input);
    if (url.includes("business/profile/")) {
      return Promise.resolve(json({
        name: "Operi Fuel",
        category: "Fuel",
        currency: "KES",
        currencies: ["KES", "USD"],
        timezone: "Africa/Nairobi",
        currency_locked: true,
        operating_hours: { Mon: ["08:00", "18:00"] },
        has_logo: true,
        locations: ["Main Station"],
      }));
    }
    return Promise.resolve(json({ large_sale_threshold: "5000.00" }));
  });
  vi.stubGlobal("fetch", fetcher);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><BusinessSettings session={session} /></QueryClientProvider>);

  expect(await screen.findByText(/Posted financial records lock the reporting currency/)).toBeInTheDocument();
  expect(screen.getByText("Main Station")).toBeInTheDocument();
  const input = await screen.findByLabelText(/Amount \(KES\)/);
  expect(input).toHaveValue("5000.00");
  const user = userEvent.setup();
  await user.clear(input);
  await user.type(input, "7500.00");
  await user.click(screen.getByRole("button", { name: "Save threshold" }));

  await waitFor(() => {
    const post = fetcher.mock.calls.find(call => String(call[0]).includes("notifications/thresholds/") && call[1]?.method === "POST");
    expect(post).toBeTruthy();
    expect(JSON.parse(String(post![1]?.body))).toEqual({ large_sale_threshold: "7500.00" });
  });
});

it("displays voided status and revised payment method on receipt", () => {
  const sale: Sale = {
    id: "11111111-1111-1111-1111-111111111111",
    total: "1800.00",
    currency: "KES",
    created_at: "2026-12-04T10:00:00Z",
    business_date: "2026-12-04",
    voided: true,
    items: [{ product_id: "p1", name: "Diesel", unit: "litres", price: "180.00", quantity: "10", total: "1800.00" }],
    payments: [{ id: "pay1", method: "cash", amount: "1800.00", reference: "", status: "reported", revised_method: "mobile_money", revised_reference: "MP-1" }],
  };
  render(<Receipt sale={sale} business="Operi Fuel" hasLogo />);
  expect(screen.getByText("Voided sale")).toBeInTheDocument();
  expect(screen.getByText(/Revised: mobile money MP-1/)).toBeInTheDocument();
});
