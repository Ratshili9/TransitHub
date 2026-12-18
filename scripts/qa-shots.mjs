// TransitHub v0.2 (Limpopo launch) — README screenshot capture (end-to-end demo flow).
//
// Prereq: backend on :8000 serving the built frontend with a FRESH seed (TH_RESET=1)
// and an owner code, e.g.:
//   $env:TH_RESET="1"; $env:TH_ADMIN_CODE="<your-owner-code>"; .\scripts\start-demo.ps1 -NoBuild
// Then: node scripts/qa-shots.mjs   (owner code via env QA_ADMIN_CODE; default demo "TH-OWNER-4821")
// Output: docs/screenshots/01-home.png … 17-wallet.png (17 files) + summary JSON.
//
// Demo staff codes used here are the documented fictional seed codes (README):
//   driver 412806 = Tebogo Mokoena · Bus 101 · LP1 · t-lp1-01
//   operator PM-7K4Q2X = Polokwane Metro
// They are demo-only and must be rotated before any real launch.
import pw from "../.tools/node_modules/playwright-core/index.js";
import fs from "node:fs";
import path from "node:path";

const { chromium } = pw;
const BASE = process.env.BASE_URL || "http://127.0.0.1:8000";
const CHROME = process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const ADMIN_CODE = process.env.QA_ADMIN_CODE || "TH-OWNER-4821";
const OUT = path.resolve("docs/screenshots");
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ executablePath: CHROME, headless: true });
const errors = [];
function watch(page, tag) {
  page.on("pageerror", (e) => errors.push(`[${tag}] pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errors.push(`[${tag}] console: ${m.text().slice(0, 200)}`);
  });
}

const STATIC_NAV = `.bottom-nav{position:absolute !important;}`;
const STATIC_ROUTE = `${STATIC_NAV}
  .route-cta{position:static !important;left:auto !important;bottom:auto !important;transform:none !important;width:auto !important;pointer-events:auto !important;}
  .route-cta__inner{background:transparent !important;border-top:0 !important;box-shadow:none !important;backdrop-filter:none !important;padding:14px 0 0 !important;}
`;
const STATIC_BOOK = `.book-foot{position:static !important;left:auto !important;bottom:auto !important;transform:none !important;width:auto !important;box-shadow:none !important;margin:18px -20px -20px !important;border-radius:0 !important;}`;

async function save(page, name, opts = {}) {
  let tag = null;
  if (opts.css) {
    tag = await page.addStyleTag({ content: opts.css });
    await page.waitForTimeout(320);
  }
  await page.screenshot({ path: path.join(OUT, name), fullPage: opts.fullPage ?? false, animations: "disabled" });
  if (tag) await tag.evaluate((el) => el.remove());
  console.log("saved", name);
}

const mobile = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
  locale: "en-ZA",
  timezoneId: "Africa/Johannesburg",
});
const page = await mobile.newPage();
watch(page, "passenger");

async function go(url, wait = 2600) {
  await page.goto(BASE + url, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(wait);
}

// 01 — Home (full page, nav pinned to the bottom of the long image)
await go("/", 3000);
await page.waitForSelector(".map-sheet, a[href^='/routes/lp'], a[href^='/routes/lc']", { timeout: 15000 }).catch(() => {});
await page.waitForTimeout(800);
await save(page, "01-home.png", { fullPage: true, css: STATIC_NAV });

// 02 — Live map with a local bus selected (taller viewport so the driver/operator cards show)
await page.setViewportSize({ width: 390, height: 1230 });
await go("/map", 3400);
await page.waitForSelector(".map-chip", { timeout: 15000 });
await page.waitForTimeout(1200);
await page.locator(".map-chip").first().click();
await page.waitForTimeout(1800);
await page.screenshot({ path: path.join(OUT, "02-live-map.png"), animations: "disabled" });
console.log("saved 02-live-map.png");
await page.setViewportSize({ width: 390, height: 844 });

// 03 — Route detail LP1 (full page)
await go("/routes/lp1", 3400);
await page.waitForSelector("text=Polokwane – Seshego – Mankweng", { timeout: 15000 });
await page.waitForTimeout(1600);
await save(page, "03-route-detail.png", { fullPage: true, css: STATIC_ROUTE });

// 04 — Buy a pass: Flora Park → Mankweng Hospital, Bus 101, 2 passengers, new PIN
await go("/book/lp1?trip=t-lp1-01", 3400);
await page.waitForSelector("input[name='book-board']", { timeout: 15000 });
await page.locator("input[name='book-board'][value='flora-park']").check({ force: true });
await page.waitForTimeout(700);
await page.locator("input[name='book-alight'][value='mankweng-hospital']").check({ force: true }).catch(async () => {
  await page.locator("input[name='book-alight']").last().check({ force: true });
});
await page.waitForTimeout(600);
await page.getByRole("button", { name: "Add one passenger" }).click();
await page.waitForTimeout(600);
const trip101 = page.locator("input[name='book-trip'][value='t-lp1-01']");
if ((await trip101.count()) && !(await trip101.isChecked())) {
  await trip101.check({ force: true });
  await page.waitForTimeout(500);
}
const newPin = page.locator("input[name='book-new-pin']");
const confirmPin = page.locator("input[name='book-confirm-pin']");
if (await newPin.count()) {
  await newPin.fill("4821");
  await confirmPin.fill("4821");
} else {
  await page.locator("#book-pin").fill("4821");
}
await page.waitForTimeout(1000);
await save(page, "04-buy-pass.png", { fullPage: true, css: STATIC_BOOK });

// 05 — Pay → boarding pass
const payBtn = page.getByRole("button", { name: /^(Set PIN & pay|Pay) .*credits?$/ }).first();
await payBtn.click();
await page.waitForURL(/\/pass\//, { timeout: 20000 });
await page.waitForTimeout(3400);
await page.waitForSelector(".pass-ticket", { timeout: 15000 }).catch(() => {});
await save(page, "05-boarding-pass.png", { fullPage: true });
const passId = page.url().split("/pass/")[1]?.split("?")[0] || "";
const walletAfter = await page.evaluate(async () => {
  const id = localStorage.getItem("th_device_id");
  const res = await fetch("/api/wallet", { headers: { "X-Device-Id": id } });
  return res.json();
});
const newPass = walletAfter.passes?.[0] || null;

// 06 — Public operator profile (full page)
await go("/operators/polokwane-metro", 3000);
await page.waitForSelector("text=Polokwane Metro", { timeout: 15000 });
await page.waitForTimeout(900);
await save(page, "06-operator-profile.png", { fullPage: true, css: STATIC_NAV });

// 07 — Report a concern sheet, opened from the live-map bus card (filled, not submitted)
await page.setViewportSize({ width: 390, height: 844 });
await go("/map", 3400);
await page.waitForSelector(".map-chip", { timeout: 15000 });
await page.waitForTimeout(1200);
await page.locator(".map-chip").first().click();
await page.waitForTimeout(1500);
await page.getByRole("button", { name: /Report a concern/i }).first().click();
await page.waitForTimeout(700);
await page.locator("label.report-cat", { hasText: "Reckless driving" }).click().catch(async () => {
  await page.getByText("Reckless driving", { exact: true }).click();
});
await page.locator("#report-message").fill(
  "The bus pulled out of Seshego Circle without indicating and braked hard at the next stop. Registration BF 12 AB L, around 08:15."
);
await page.waitForTimeout(700);
await page.screenshot({ path: path.join(OUT, "07-report-concern.png"), animations: "disabled" });
console.log("saved 07-report-concern.png");
await page.keyboard.press("Escape").catch(() => {});

// 08 — Driver console (logged in as Tebogo Mokoena, Bus 101, LP1) — taller viewport for the manifest
const driverPage = await mobile.newPage();
watch(driverPage, "driver");
await driverPage.setViewportSize({ width: 390, height: 1240 });
await driverPage.goto(BASE + "/driver", { waitUntil: "domcontentloaded" });
await driverPage.waitForTimeout(2200);
await driverPage.locator("input").first().fill("412806");
await driverPage.getByRole("button", { name: /^Sign in$/ }).click();
await driverPage.waitForTimeout(3200);
await driverPage.goto(BASE + "/driver/trip/t-lp1-01", { waitUntil: "domcontentloaded" });
await driverPage.waitForTimeout(3400);
await driverPage.screenshot({ path: path.join(OUT, "08-driver-console.png"), animations: "disabled" });
console.log("saved 08-driver-console.png");
await driverPage.close();

// 09–11 — Operator dashboard as Polokwane Metro (desktop)
const desktop = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, locale: "en-ZA", timezoneId: "Africa/Johannesburg" });
const opPage = await desktop.newPage();
watch(opPage, "operator");
await opPage.goto(BASE + "/operator", { waitUntil: "domcontentloaded" });
await opPage.waitForTimeout(2200);
await opPage.locator("input").first().fill("PM-7K4Q2X");
await opPage.getByRole("button", { name: /^Sign in/i }).first().click();
await opPage.waitForTimeout(3800);
await opPage.screenshot({ path: path.join(OUT, "09-operator-dashboard.png"), animations: "disabled" });
console.log("saved 09-operator-dashboard.png");
for (const [view, file] of [["drivers", "10-operator-drivers.png"], ["reports", "11-operator-reports.png"]]) {
  await opPage.goto(`${BASE}/operator?view=${view}`, { waitUntil: "domcontentloaded" });
  await opPage.waitForTimeout(3000);
  await opPage.screenshot({ path: path.join(OUT, file), animations: "disabled" });
  console.log("saved", file);
}
await desktop.close();

// 12–15 — Platform owner Admin console (desktop)
const desk2 = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, locale: "en-ZA", timezoneId: "Africa/Johannesburg" });
const adminPage = await desk2.newPage();
watch(adminPage, "admin");
await adminPage.goto(BASE + "/admin", { waitUntil: "domcontentloaded" });
await adminPage.waitForTimeout(2200);
await adminPage.locator("input").first().fill(ADMIN_CODE);
await adminPage.getByRole("button", { name: /Sign in/i }).first().click();
await adminPage.waitForTimeout(3600);
await adminPage.screenshot({ path: path.join(OUT, "12-admin-overview.png"), animations: "disabled" });
console.log("saved 12-admin-overview.png");
for (const [view, file] of [["operators", "13-admin-operators.png"], ["ads", "14-admin-ads.png"], ["regions", "15-admin-regions.png"]]) {
  await adminPage.goto(`${BASE}/admin?view=${view}`, { waitUntil: "domcontentloaded" });
  await adminPage.waitForTimeout(3000);
  await adminPage.screenshot({ path: path.join(OUT, file), animations: "disabled" });
  console.log("saved", file);
}
await desk2.close();

// 16 — How to ride (viewport: hero + first steps)
await page.setViewportSize({ width: 390, height: 900 });
await go("/guide", 2600);
await page.waitForSelector("text=Never taken a bus?", { timeout: 15000 });
await page.waitForTimeout(900);
await save(page, "16-how-to-ride.png");

// 17 — Wallet after the purchase (full page, nav pinned)
await page.setViewportSize({ width: 390, height: 844 });
await go("/wallet", 3000);
await page.waitForSelector("text=Available credits", { timeout: 15000 }).catch(() => {});
await page.waitForTimeout(900);
await save(page, "17-wallet.png", { fullPage: true, css: STATIC_NAV });

const summary = {
  base: BASE,
  passId,
  passReference: newPass?.reference ?? null,
  passStatus: newPass?.status ?? null,
  boardingCode: newPass?.boarding_code ?? null,
  passengers: newPass?.passengers ?? null,
  walletCredits: walletAfter.credits ?? null,
  errors,
};
fs.writeFileSync(path.resolve(".tools/shots-summary.json"), JSON.stringify(summary, null, 2));
console.log(JSON.stringify(summary, null, 2));
await browser.close();
if (errors.length) {
  console.error("Browser errors detected — review the list above.");
  process.exitCode = 1;
}
