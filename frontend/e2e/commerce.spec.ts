import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Locator, type Page } from "@playwright/test";

type Credentials = { email: string; password: string; totp_secret?: string };

function authenticatorCode(base32: string) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...base32].map(c => alphabet.indexOf(c).toString(2).padStart(5, "0")).join("");
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map(byte => parseInt(byte, 2)));
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const mac = createHmac("sha1", key).update(step).digest();
  const offset = mac[mac.length - 1] & 15;
  return ((mac.readUInt32BE(offset) & 0x7fffffff) % 1000000).toString().padStart(6, "0");
}

async function signIn(page: Page, creds: Credentials) {
  await page.goto("/login");
  await page.getByLabel("Email", {exact: true}).fill(creds.email);
  await page.getByLabel("Password", {exact: true}).fill(creds.password);
  await page.getByRole("button", {name: "Sign in", exact: true}).click();
  if (creds.totp_secret) {
    await page.getByLabel("Authentication code").fill(authenticatorCode(creds.totp_secret));
    await page.getByRole("button", {name: "Verify and sign in"}).click();
  }
  await expect(page.getByRole("heading", {name: "Overview"})).toBeVisible();
}

async function saveEvidence(page: Page, name: string) {
  const output = process.env.OPERILEDGER_E2E_EVIDENCE_DIR;
  if (output) {
    await page.evaluate(() => window.scrollTo({top:0, behavior:"instant"}));
    await page.screenshot({path: join(output, name + ".png"), fullPage: true, animations: "disabled"});
  }
}

async function confirmAction(page: Page, button: Locator, endpoint: string) {
  const [response] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === "/api/v1/" + endpoint && r.request().method() === "POST"),
    button.click(),
  ]);
  expect(response.status(), endpoint).toBe(201);
  return response;
}

// Select the exact product created by this test, independently of display formatting.
async function selectCreatedStockProduct(page: Page, response: Awaited<ReturnType<typeof confirmAction>>, name: string, sku: string) {
  const product = await response.json() as {id: string; name: string; sku: string; unit: string; tracks_stock: boolean};
  expect(product).toMatchObject({name, sku, unit: "litres", tracks_stock: true});
  expect(product.id).toEqual(expect.any(String));
  expect(product.id).not.toBe("");
  await expect(page.getByText(/Confirmed product/)).toBeVisible();
  await page.getByRole("button", {name: "Receive stock"}).click();
  const select = page.locator('select[name="product_id"]');
  await select.selectOption({value: product.id});
  await expect(select).toHaveValue(product.id);
  const selected = select.locator("option:checked");
  await expect(selected).toContainText(name);
  await expect(selected).toContainText(sku);
  await expect(selected).toContainText(product.unit);
}

test("landed fuel costs, operating profit, claim review and independent collections", async ({page, browser, baseURL}) => {
  test.setTimeout(150000);
  const fixture = JSON.parse(readFileSync(process.env.OPERILEDGER_E2E_FIXTURE!, "utf8")).financial;
  const faults: string[] = [];
  function watch(target: Page) {
    target.on("pageerror", error => faults.push(error.message));
    target.on("console", message => {if (message.type() === "error") faults.push(message.text());});
    target.on("response", response => {if (response.status() >= 400) faults.push(response.status() + " " + new URL(response.url()).pathname);});
    target.on("requestfailed", request => {
      const error = request.failure()?.errorText ?? "";
      if (error !== "net::ERR_ABORTED") faults.push(error + " " + new URL(request.url()).pathname);
    });
  }
  watch(page);
  await signIn(page, fixture.owner);
  const nav = page.getByRole("navigation", {name: "Workspace", exact: true});
  await nav.getByRole("link", {name: "Inventory"}).click();
  await page.getByRole("button", {name: "Add product"}).click();
  await page.getByLabel("Product name").fill("Forecourt diesel");
  await page.getByText("Advanced product settings",{exact:true}).click();
  await page.getByLabel("SKU").fill("FUEL-ACCEPT");
  await page.getByLabel("Unit", {exact: true}).fill("litres");
  await page.getByLabel("Selling price").fill("180");
  await page.getByLabel("Create without stock (advanced)").check();
  const createdProduct = await confirmAction(page, page.getByRole("button", {name: "Create product"}), "products/");
  await selectCreatedStockProduct(page, createdProduct, "Forecourt diesel", "FUEL-ACCEPT");
  await page.getByLabel("Quantity", {exact: true}).fill("10000");
  await page.getByLabel("How was the buying cost quoted?").selectOption("total");
  // The cost-mode select contains the same words as the input label. Target the textbox.
  await page.getByRole("textbox", {name:"Total purchase cost", exact:true}).fill("1500000");
  await page.getByText("Additional purchase details (optional)",{exact:true}).click();
  await page.getByLabel("Inbound transport").fill("40000");
  await page.getByLabel("Loading and handling").fill("10000");
  await page.getByLabel("Reference", {exact: true}).fill("C-D-DELIVERY");
  const delivery = await confirmAction(page, page.getByRole("button", {name: "Record receipt"}), "stock-receipts/");
  const receiptId = (await delivery.json()).id;
  await expect(page.getByText(/Confirmed stock receipt/)).toBeVisible();

  const mobile = await browser.newContext({baseURL, viewport:{width:390,height:844}, isMobile:true, hasTouch:true, reducedMotion:"reduce"});
  const staff = await mobile.newPage();
  watch(staff);
  await signIn(staff, fixture.employee);
  await staff.getByRole("navigation", {name:"Mobile workspace"}).getByRole("link", {name:"Record sale"}).click();
  await staff.getByLabel("Quantity", {exact:true}).fill("1000");
  await confirmAction(staff, staff.getByRole("button", {name:"Confirm sale"}), "sales/");
  await expect(staff.getByRole("article")).toContainText("KES 180,000.00");
  await staff.goto("/");
  await expect(staff.getByText("9000 litres", {exact:true})).toBeVisible();
  expect(await staff.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await saveEvidence(staff, "employee-mobile");
  await staff.getByRole("link", {name:"Submit expense"}).click();
  await staff.locator('select[name="category_id"]').selectOption({label:"Maintenance"});
  await staff.getByLabel("Amount", {exact:true}).fill("500");
  await staff.getByLabel("Description").fill("Cashier safety gloves");
  await staff.getByLabel("Business reason").fill("Forecourt cleaning");
  await confirmAction(staff, staff.getByRole("button", {name:"Submit expense"}), "claims/");
  await expect(staff.getByText("Cashier safety gloves", {exact:true})).toBeVisible();
  await staff.goto("/reports");
  await expect(staff.getByRole("heading", {name:"Overview",exact:true})).toBeVisible();
  await staff.getByRole("button", {name:"Sign out from mobile"}).click();
  await expect(staff.getByRole("heading", {name:"Sign in",exact:true})).toBeVisible();
  await mobile.close();

  await nav.getByRole("link", {name:"Expenses"}).click();
  await page.getByRole("button", {name:/500.00 · Details/}).click();
  await page.getByLabel("Approval reason", {exact:true}).filter({visible:true}).fill("Receipt reviewed");
  await confirmAction(page, page.getByRole("button", {name:"Approve claim",exact:true}), "claim-decisions/");
  await expect(page.getByRole("button", {name:"Post approved expense"})).toBeVisible();
  await page.getByRole("button", {name:"Ledger",exact:true}).click();
  await page.locator('select[name="category_id"]').selectOption({label:"Maintenance"});
  await page.getByLabel("Amount", {exact:true}).fill("12000");
  await page.getByLabel("Description", {exact:true}).fill("Forecourt maintenance");
  await confirmAction(page, page.getByRole("button", {name:"Post expense"}), "expenses/");

  await nav.getByRole("link", {name:"Cash & shifts"}).click();
  await page.getByRole("button", {name:"Accounts",exact:true}).click();
  await page.getByLabel("Account name").fill("Forecourt till");
  await confirmAction(page, page.getByRole("button", {name:"Create account"}), "reconciliation/accounts/");
  await page.getByRole("button", {name:"Collections",exact:true}).click();
  const receiptForm = page.locator("form").filter({has:page.getByRole("button", {name:"Record verified receipt"})});
  await receiptForm.locator('select[name="account_id"]').selectOption({label:"Forecourt till · cash"});
  await receiptForm.getByLabel("Reference").fill("C-D-COUNT");
  await receiptForm.getByLabel("Gross amount").fill("178000");
  await confirmAction(page, receiptForm.getByRole("button"), "reconciliation/receipts/");
  const matchForm = page.locator("form").filter({has:page.getByRole("button", {name:"Confirm allocation"})});
  await matchForm.locator('select[name="receipt_id"]').selectOption({index:1});
  await matchForm.locator('select[name="payment_id"]').selectOption({index:1});
  await page.getByLabel("Amount to match").fill("170000");
  await confirmAction(page, page.getByRole("button", {name:"Confirm allocation"}), "reconciliation/matches/");
  await page.getByRole("button", {name:"Allocations", exact:true}).click();
  await page.getByText("C-D-COUNT · KES 170,000.00 · Matched").click();
  await page.getByLabel("Reason for reversing").fill("Correct amount confirmed against the physical till count");
  await confirmAction(page, page.getByRole("button", {name:"Reverse this allocation"}), "reconciliation/matches/reverse/");
  await expect(page.getByText("C-D-COUNT · KES 170,000.00 · Reversed")).toBeVisible();
  await page.getByRole("button", {name:"Collections", exact:true}).click();
  await matchForm.locator('select[name="receipt_id"]').selectOption({index:1});
  await matchForm.locator('select[name="payment_id"]').selectOption({index:1});
  await page.getByLabel("Amount to match").fill("178000");
  await confirmAction(page, page.getByRole("button", {name:"Confirm allocation"}), "reconciliation/matches/");

  await nav.getByRole("link", {name:"Overview"}).click();
  await expect(page.getByRole("link", {name:"Operating profit details"})).toHaveText("KES 13,000.00");
  await expect(page.getByRole("link", {name:"Verified collections details"})).toHaveText("KES 178,000.00");
  await expect(page.getByRole("link", {name:"Collection variance details"})).toHaveText("KES -2,000.00");
  await expect(page.getByRole("link", {name:"Stock valuation details"})).toHaveText("KES 1,395,000.00");
  await page.getByLabel("Period", {exact:true}).selectOption("This month");
  await expect(page.getByRole("link", {name:"Operating profit details"})).toHaveText("KES 13,000.00");
  await saveEvidence(page, "owner-performance");
  const summary = await (await page.request.get("/api/v1/reports/")).json();
  expect(summary.profit_loss).toMatchObject({net_revenue:"180000.00", cogs:"155000.00", gross_profit:"25000.00",
    operating_expenses:"12000.00", operating_profit:"13000.00"});
  await page.getByRole("link", {name:"Buying and landed unit costs details"}).click();
  await expect(page.getByRole("combobox", {name:/^Register/})).toHaveValue("purchase-prices");
  const line = page.getByRole("row").filter({hasText:"C-D-DELIVERY"});
  await expect(line).toContainText("150.000000");
  await expect(line).toContainText("155.000000");
  await page.getByRole("button", {name:"Financial statements"}).click();
  await expect(page.getByRole("listitem").filter({has:page.getByText("operating profit", {exact:true})})).toContainText("KES 13,000.00");
  await saveEvidence(page, "profit-and-loss");
  await nav.getByRole("link", {name:"Cash & shifts"}).click();
  await page.getByRole("button", {name:"Creditors",exact:true}).click();
  await page.getByLabel("Supplier name").fill("Kijani Supply");
  await confirmAction(page, page.getByRole("button", {name:"Add supplier"}), "reconciliation/suppliers/");
  const invoice = page.locator("form").filter({has:page.getByRole("button", {name:"Link supplier invoice"})});
  await invoice.locator('select[name="supplier_id"]').selectOption({label:"Kijani Supply"});
  await invoice.getByLabel("Source identifier").fill(receiptId);
  await invoice.getByLabel("Invoice reference").fill("INV-DIESEL");
  await invoice.getByLabel("Due date").fill(await invoice.getByLabel("Issue date").inputValue());
  await confirmAction(page, invoice.getByRole("button"), "reconciliation/invoices/");
  await page.getByText("Return purchased stock", {exact:true}).click();
  const returned = page.locator("form").filter({has:page.getByRole("button", {name:"Post supplier return"})});
  await returned.locator('select[name="invoice_id"]').selectOption({label:"Kijani Supply · INV-DIESEL"});
  await returned.getByLabel("Quantity returned in base units").fill("10");
  await returned.getByLabel("Agreed credit note amount").fill("1500");
  await returned.getByLabel("Supplier credit note reference").fill("CREDIT-10");
  await returned.getByLabel("Reason for returning stock").fill("Sealed surplus accepted by supplier");
  await confirmAction(page, returned.getByRole("button"), "reconciliation/supplier-returns/");
  await page.getByText("Kijani Supply · CREDIT-10 · KES 1,500.00").click();
  await expect(page.getByText(/Applied to payable KES 1,500.00/)).toContainText("Refund outstanding KES 0.00");
  await page.getByRole("button", {name:"Sign out",exact:true}).click();
  await expect(page.getByRole("heading", {name:"Sign in",exact:true})).toBeVisible();
  expect(faults).toEqual([]);
});

test("owner receives stock; employee recovers a committed sale after a lost response; journal balances", async ({page, browser, baseURL}) => {
  const fixture: Record<"owner" | "employee", Credentials> = JSON.parse(readFileSync(process.env.OPERILEDGER_E2E_FIXTURE!, "utf8"));
  await signIn(page, fixture.owner);
  const ownerNav = page.getByRole("navigation", {name: "Workspace", exact: true});
  await ownerNav.getByRole("link", {name: "Inventory"}).click();
  await page.getByRole("button", {name: "Add product"}).click();
  await page.getByLabel("Product name").fill("Synthetic diesel");
  await page.getByText("Advanced product settings",{exact:true}).click();
  await page.getByLabel("SKU").fill("E2E-DIESEL");
  await page.getByLabel("Unit", {exact: true}).fill("litres");
  await page.getByLabel("Selling price").fill("180.00");
  await page.getByLabel("Stock type").selectOption("opening");
  await page.getByLabel("Initial quantity (litres)").fill("10000");
  await page.getByLabel("Buying price per litres (KES)").fill("150");
  const createdProduct = await confirmAction(page, page.getByRole("button", {name: "Save product and stock"}), "products/");
  expect(await createdProduct.json()).toMatchObject({name:"Synthetic diesel",sku:"E2E-DIESEL",unit:"litres"});
  await expect(page.getByText(/Confirmed product/)).toBeVisible();

  const mobile = await browser.newContext({
    baseURL, viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true,
    reducedMotion: "reduce", serviceWorkers: "block",
  });
  const staff = await mobile.newPage();
  await signIn(staff, fixture.employee);
  const staffNav = staff.getByRole("navigation", {name: "Mobile workspace"});
  await expect(staffNav.getByRole("link", {name: "Journal"})).toHaveCount(0);
  await expect(staff.getByText("Gross profit", {exact: true})).toHaveCount(0);
  await staffNav.getByRole("link", {name: "Record sale"}).click();
  await staff.getByLabel("Quantity", {exact: true}).fill("100");
  await expect(staff.getByText("KES 18,000.00")).toBeVisible();
  let committed = 0;
  await staff.route("**/api/v1/sales/", async route => {
    const result = await route.fetch();
    committed = result.status();
    await route.abort("connectionreset");
  }, {times: 1});
  await staff.getByRole("button", {name: "Confirm sale"}).click();
  await expect(staff.getByRole("heading", {name: "Pending submission"})).toBeVisible();
  expect(committed).toBe(201);
  await expect(staff.getByText("Confirmed sale", {exact: true})).toHaveCount(0);
  await staff.getByRole("button", {name: "Check status and retry"}).click();
  await expect(staff.getByText("Confirmed sale", {exact: true})).toBeVisible();
  await expect(staff.getByRole("article")).toContainText("KES 18,000.00");
  const employeeReport = await staff.request.get("/api/v1/dashboard/");
  expect(employeeReport.headers()["cache-control"]).toContain("no-store");
  const report = await employeeReport.json();
  expect(report).toMatchObject({sales_count: 1, revenue: "18000.00"});
  expect(report).not.toHaveProperty("cogs");
  expect(report).not.toHaveProperty("gross_profit");
  const employeeSales = await (await staff.request.get("/api/v1/sales/")).json();
  expect(employeeSales.sales[0]).not.toHaveProperty("original_gross_profit");
  expect((await staff.request.get("/api/v1/journals/")).status()).toBe(403);
  await mobile.close();

  await ownerNav.getByRole("link", {name: "Overview"}).click();
  await expect(page.getByRole("link", {name: /Gross profit/})).toContainText("KES 3,000.00");
  await expect(page.getByRole("link", {name: /Inventory value/})).toContainText("KES 1,485,000.00");
  await expect(page.getByText("9900 litres")).toBeVisible();
  await ownerNav.getByRole("link", {name: "Journal"}).click();
  const entry = page.locator("details").filter({has: page.locator("summary strong", {hasText: /^sale$/})});
  await expect(entry).toHaveCount(1);
  await entry.locator("summary").click();
  await expect(entry.getByRole("row").filter({hasText: "clearing"})).toContainText("18000.00");
  await expect(entry.getByRole("row").filter({hasText: "revenue"})).toContainText("18000.00");
  await expect(entry.getByRole("row").filter({hasText: "cogs"})).toContainText("15000.00");
  await expect(entry.getByRole("row").filter({hasText: "inventory"})).toContainText("15000.00");
  const rows = await entry.locator("tbody tr").allTextContents();
  expect(rows.length).toBe(4);
  const columns = await entry.locator("tbody tr").evaluateAll(rows =>
    rows.map(row => Array.from(row.querySelectorAll("td")).slice(1).map(cell => cell.textContent ?? "")));
  const cents = (value: string) => BigInt(value.replace(".", ""));
  expect(columns.reduce((sum, [debit, credit]) => sum + cents(debit) - cents(credit), 0n)).toBe(0n);
  await ownerNav.getByRole("link", {name:"Inventory"}).click();
  for (const [name, sku, price] of [["Pump inspection","INSPECT","60"],["Meter calibration","CAL","40"]]) {
    await page.getByRole("button", {name:"Add product"}).click();
    await page.getByLabel("Product name").fill(name);
    await page.getByText("Advanced product settings",{exact:true}).click();
    await page.getByLabel("SKU").fill(sku);
    await page.getByLabel("Unit", {exact:true}).fill("jobs");
    await page.getByLabel("Selling price").fill(price);
    await page.getByLabel("Track stock").uncheck();
    await confirmAction(page, page.getByRole("button",{name:"Create product"}), "products/");
    await expect(page.getByText(/Confirmed product/)).toBeVisible();
  }
  await ownerNav.getByRole("link", {name:"Sales",exact:true}).click();
  await page.locator("summary strong").filter({hasText:"KES 18,000.00"}).click();
  await page.getByText("Replace a wrong-product sale",{exact:true}).click();
  const replace = page.locator("form").filter({has:page.getByRole("button",{name:"Confirm replacement sale"})});
  await replace.getByRole("combobox").first().selectOption({label:"Pump inspection · INSPECT"});
  await replace.getByLabel("Quantity",{exact:true}).fill("1");
  await replace.getByRole("button",{name:"Add item"}).click();
  await replace.getByRole("combobox").nth(1).selectOption({label:"Meter calibration · CAL"});
  await replace.getByLabel("Quantity 2").fill("1");
  await replace.getByRole("button",{name:"Split payment"}).click();
  await replace.getByLabel("Payment amount 1").fill("75");
  await replace.getByLabel("Payment amount 2").fill("25");
  await replace.getByLabel("Payment reference").fill("E2E-MOBILE");
  await replace.getByLabel("Reason for replacement").fill("Pump work billed as a stock delivery");
  await replace.getByRole("checkbox").check();
  const changed = await confirmAction(page, replace.getByRole("button",{name:"Confirm replacement sale"}), "sale-voids/");
  const {sale_id, replacement_id} = await changed.json();
  const sales = (await (await page.request.get("/api/v1/sales/")).json()).sales;
  expect(sales.find((s:{id:string})=>s.id===sale_id)).toMatchObject({total:"18000.00",voided:true});
  expect(sales.find((s:{id:string})=>s.id===replacement_id)).toMatchObject({total:"100.00",
    items:expect.arrayContaining([expect.objectContaining({total:"60.00"}),expect.objectContaining({total:"40.00"})]),
    payments:expect.arrayContaining([expect.objectContaining({method:"cash",amount:"75.00"}),expect.objectContaining({method:"mobile_money",amount:"25.00"})])});
  await ownerNav.getByRole("link",{name:"Overview"}).click();
  await expect(page.getByRole("link", {name:/Inventory value/})).toContainText("KES 1,500,000.00");
});

test("installed worker serves a generic offline screen and caches only public resources", async ({page, context}) => {
  const creds = JSON.parse(readFileSync(process.env.OPERILEDGER_E2E_FIXTURE!, "utf8")).employee;
  await signIn(page, creds);
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  // Activation takes control on the next navigation.
  await page.reload();
  await expect(page.getByRole("heading", {name: "Overview"})).toBeVisible();
  expect(await page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true);
  const manifest = await (await page.request.get("/manifest.webmanifest")).json();
  expect(manifest).toMatchObject({display:"standalone",start_url:"/"});
  const icons = await page.evaluate(async () => {
    const dimensions = [];
    for (const path of ["/icon-192.png", "/icon-512.png"]) {
      const bitmap = await createImageBitmap(await (await fetch(path)).blob());
      dimensions.push([bitmap.width, bitmap.height]);
      bitmap.close();
    }
    return dimensions;
  });
  expect(icons).toEqual([[192, 192], [512, 512]]);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", {name:"Skip to content"})).toBeFocused();
  await page.keyboard.press("Enter");
  const cachedPaths = await page.evaluate(async () => {
    const urls: string[] = [];
    for (const name of await caches.keys()) {
      const requests = await (await caches.open(name)).keys();
      urls.push(...requests.map(request => new URL(request.url).pathname));
    }
    return urls.sort();
  });
  expect(cachedPaths).toEqual(["/icon-192.png", "/icon-512.png", "/offline.html"]);
  await context.setOffline(true);
  await page.goto("/sales");
  await expect(page.getByRole("heading", {name: /offline/i})).toBeVisible();
  await expect(page.getByText("Browser test shop", {exact:true})).toHaveCount(0);
  await context.setOffline(false);
  await page.getByRole("link", {name: "Reconnect to OperiLedger"}).click();
  await expect(page.getByRole("heading", {name: "Overview"})).toBeVisible();
});


test("public landing page, sign in and registration navigation", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", {name:/Record sales.*Track stock.*Know your profit/i})).toBeVisible();
  await page.getByRole("navigation", {name:"Account access"}).getByRole("link", {name:"Sign in"}).click();
  await expect(page.getByRole("heading",{name:"Sign in",exact:true})).toBeVisible();
  await page.getByRole("link",{name:"Back to website"}).click();
  await expect(page.getByRole("navigation",{name:"Account access"})).toBeVisible();
});
