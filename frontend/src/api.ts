export type Session = {
  authenticated: true;
  local_password_only?: boolean;
  co_owner?: boolean;
  demo_session?: boolean;
  membership_id: number;
  role: "owner" | "manager" | "employee";
  permissions: string[];
  user: { id: number; email: string; name: string };
  business: { id: string; name: string; currency: string; timezone: string; has_logo?:boolean };
};

export type AuthState = Session | { authenticated: false; demo_available?: boolean; mfa_required?: boolean; enrollment_secret?: string };
export type Product = {
  id: string; sku: string; name: string; unit: string; price: string; price_version: number;
  tracks_stock: boolean; quantity_precision: number; available: string | null;
  average_unit_cost?:string|null;
  barcode?:string; active?:boolean; reorder_threshold?:string|null; low_stock?:boolean; unit_id?:string|null; tank_capacity?:string|null;
};
export type Sale = {
  id: string; total: string; currency: string; created_at: string; business_date: string;
  voided?: boolean;
  original_gross_profit?: string;
  credit_at_sale?:string; credit_due_date?:string|null;
  items: { product_id: string; name: string; unit: string; price: string; quantity: string; total: string; discount?:string }[];
  payments: { id?: string; method: string; amount: string; reference: string; status: string; revised_method?: string; revised_reference?: string }[];
};
export type Dashboard = {
  business_date: string; currency: string; sales_count: number; revenue: string;
  unread_count?:number;
  cogs?: string; gross_profit?: string; inventory_value?: string;
  products: Product[]; recent_sales: Pick<Sale, "id" | "total" | "created_at">[];
  additions_today?: {product_id: string; name: string; unit: string; quantity: string}[];
  quantities_sold?: {product_id: string; name: string; unit: string; quantity: string}[];
};
export type Member = { id: number; email: string; name: string; role: string; status: string; permissions: string[] };
export type Journal = { id: string; source: string; source_id: string; business_date: string; lines: { account: string; debit: string; credit: string }[] };

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) { super(message); }
}

export async function api<T>(path: string, body?: object, key?: string, signal?: AbortSignal): Promise<T> {
  const headers = new Headers({ Accept: "application/json" });
  if (body) {
    if (!(body instanceof FormData)) headers.set("Content-Type", "application/json");
    const csrf = document.cookie.split("; ").find(part => part.startsWith("csrftoken="))?.slice(10);
    if (csrf) headers.set("X-CSRFToken", decodeURIComponent(csrf));
  }
  if (key) headers.set("Idempotency-Key", key);
  const response = await fetch("/api/v1/" + path, {
    method: body ? "POST" : "GET", body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    headers, credentials: "same-origin", cache: "no-store", signal,
  });
  let data;
  try { data = await response.json(); } catch {
    throw new ApiError(response.status, "The server returned an unreadable response. Check the operation status.");
  }
  if (!response.ok) throw new ApiError(response.status, typeof data.detail === "string" ? data.detail : "The request could not be completed.");
  return data as T;
}

export function errorMessage(error: unknown): string {
  return error instanceof TypeError ? "Connection lost. Reconnect to check your submission." :
    error instanceof Error ? error.message : "The request could not be completed.";
}

export const decimalText = (value: string) => value.includes(".") ? value.replace(/0+$/, "").replace(/\.$/, "") : value;

export function money(value: string, currency: string): string {
  // Formatting string digits preserves the precision of authoritative totals.
  const [whole, fraction = ""] = value.split(".");
  return currency + " " + whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "." + fraction.replace(/0+$/, "").padEnd(2, "0");
}

export function centsPreview(quantity: string, price: string): bigint | undefined {
  if (!/^\d{1,12}(\.\d{1,6})?$/.test(quantity) || !/^\d{1,14}(\.\d{1,4})?$/.test(price)) return;
  const [q, qf = ""] = quantity.split(".");
  const [p, pf = ""] = price.split(".");
  const numerator = BigInt(q + qf) * BigInt(p + pf) * 100n;
  const denominator = 10n ** BigInt(qf.length + pf.length);
  return (numerator * 2n + denominator) / (2n * denominator);
}

export function amountFromCents(cents: bigint) {
  const absolute=cents<0n ? -cents : cents;
  return (cents<0n ? "-" : "") + (absolute / 100n).toString() + "." + (absolute % 100n).toString().padStart(2, "0");
}

export function scope(session: Session) {
  return [session.membership_id, session.business.id, session.role, session.permissions.join(","), businessDay(session.business.timezone)];
}

export function businessDay(timezone: string) {
  const parts = new Intl.DateTimeFormat("en-GB", {year:"numeric", month:"2-digit", day:"2-digit", timeZone:timezone}).formatToParts(new Date());
  return ["year","month","day"].map(key => parts.find(part => part.type === key)?.value).join("-");
}

export const localTime = (timestamp: string, timezone: string) => new Intl.DateTimeFormat(undefined, { timeZone: timezone, hour: "2-digit", minute: "2-digit" }).format(new Date(timestamp));
