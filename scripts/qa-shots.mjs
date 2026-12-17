// TransitHub v0.1 — README screenshot capture (end-to-end demo flow).
//
// Prereq: backend running on :8000 serving the built frontend with a FRESH seed
// (TH_RESET=1), e.g. .\scripts\start-demo.ps1 -Reset.
// Run:    node scripts/qa-shots.mjs
// Output: docs/screenshots/01-home.png … 09-wallet.png (plus prints a JSON summary)
//
// The script uses a fresh browser context (new anonymous wallet with 120 welcome
// credits): Home → live map → route detail → buy a pass for 2 (Orlando Stadium →
// Park Station, Bus 412, PIN 4821) → boarding pass → driver console → operator
// dashboard → how-to-ride guide → wallet.
import pw from "../.tools/node_modules/playwright-core/index.js";
import fs from "node:fs";
import path from "node:path";

const { chromium } = pw;
const BASE = process.env.BASE_URL || "http://127.0.0.1:8000";
const CHROME = process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";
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

const mobile = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
  locale: "en-ZA",
  timezoneId: "Africa/Johannesburg",
});
const page = await mobile.newPage();
watch(page, "mobile");

let currentTag = null;
async function go(url, wait = 2600) {
  await page.goto(BASE + url, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(wait);
}
async function shot(name, { fullPage = false, css = "" } = {}) {
  if (name === currentTag) return;
  let tag = null;
  if (css) {
    tag = await page.addStyleTag({ content: css });
    await page.waitForTimeout(300);
  }
  await page.screenshot({ path: path.join(OUT, name), fullPage, animations: "disabled" });
  if (tag) await tag.evaluate((el) => el.remove());
  currentTag = name;
  console.log("saved", name);
}

// For full-page shots only: pin fixed bars to their natural position so they don't
// appear floating in the middle of the long image (the live app keeps them fixed).
const STATIC_NAV = `.bottom-nav{position:absolute !important;}`;
const STATIC_ROUTE = `${STATIC_NAV}
  .route-cta{position:static !important;left:auto !important;bottom:auto !important;transform:none !important;width:auto !important;pointer-events:auto !important;}
  .route-cta__inner{background:transparent !important;border-top:0 !important;box-shadow:none !important;backdrop-filter:none !important;padding:14px 0 0 !important;}
`;
const STATIC_BOOK = `.book-foot{position:static !important;left:auto !important;bottom:auto !important;transform:none !important;width:auto !important;box-shadow:none !important;margin:18px -20px -20px !important;border-radius:0 !important;}`;

// ---- 1. Home (full page) ----
await go("/", 2800);
await page.waitForSelector(".home-route-card, .home-live-card, a[href^='/routes/jm']", { timeout: 15000 }).catch(() => {});
await shot("01-home.png", { fullPage: true, css: STATIC_NAV });

// ---- 2. Live map: select a local bus so the detail sheet is shown ----
await go("/map", 3200);
await page.waitForSelector(".map-chip", { timeout: 15000 });
await page.waitForTimeout(1200);
await page.locator(".map-chip").first().click();
await page.waitForTimeout(1600);
await shot("02-live-map.png");

// ---- 3. Route detail JM1 (full page) ----
await go("/routes/jm1", 3200);
await page.waitForSelector("text=Soweto – CBD", { timeout: 15000 });
await page.waitForTimeout(1600);
await shot("03-route-detail.png", { fullPage: true, css: STATIC_ROUTE });

// ---- 4. Buy a pass: Orlando Stadium → Park Station, Bus 412, 2 passengers, new PIN ----
await go("/book/jm1?trip=t-jm1-01", 3200);
await page.waitForSelector("input[name='book-board']", { timeout: 15000 });
await page.locator("input[name='book-board'][value='orlando-stadium']").check({ force: true });
await page.waitForTimeout(600);
await page.locator("input[name='book-alight'][value='park-station']").check({ force: true });
await page.waitForTimeout(500);
await page.getByRole("button", { name: "Add one passenger" }).click();
await page.waitForTimeout(500);
// Ensure the pass is attached to Bus 412's trip (the driver console screenshot).
const trip412 = page.locator("input[name='book-trip'][value='t-jm1-01']");
if (await trip412.count()) {
  if (!(await trip412.isChecked())) {
    await trip412.check({ force: true });
    await page.waitForTimeout(500);
  }
}
const pinInputs = page.locator("input[name='book-new-pin'], input[name='book-confirm-pin']");
if (await pinInputs.count()) {
  await page.locator("input[name='book-new-pin']").fill("4821");
  await page.locator("input[name='book-confirm-pin']").fill("4821");
} else {
  const single = page.locator("input[name='book-pin']");
  if (await single.count()) await single.fill("4821");
}
await page.waitForTimeout(900);
await shot("04-book-pass.png", { fullPage: true, css: STATIC_BOOK });

// ---- 5. Pay → boarding pass ----
const payBtn = page.getByRole("button", { name: /^(Set PIN & pay|Pay) .*credits?$/ }).first();
await payBtn.click();
await page.waitForURL(/\/pass\//, { timeout: 20000 });
await page.waitForTimeout(3200);
await page.waitForSelector(".pass-ticket", { timeout: 15000 }).catch(() => {});
await shot("05-boarding-pass.png", { fullPage: true });
const passUrl = page.url();
const passId = passUrl.split("/pass/")[1]?.split("?")[0] || "";
const walletAfter = await page.evaluate(async () => {
  const id = localStorage.getItem("th_device_id");
  const res = await fetch("/api/wallet", { headers: { "X-Device-Id": id } });
  return res.json();
});
const newPass = walletAfter.passes?.[0] || null;

// ---- 6. Driver console for Bus 412 (taller viewport so the manifest is visible) ----
const driverPage = await mobile.newPage();
watch(driverPage, "driver");
await driverPage.setViewportSize({ width: 390, height: 1240 });
await driverPage.goto(BASE + "/driver/trip/t-jm1-01", { waitUntil: "domcontentloaded" });
await driverPage.waitForTimeout(3400);
await driverPage.screenshot({ path: path.join(OUT, "06-driver-console.png"), animations: "disabled" });
await driverPage.close();
console.log("saved 06-driver-console.png");

// ---- 7. Operator dashboard (desktop overview) ----
const desktop = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, locale: "en-ZA", timezoneId: "Africa/Johannesburg" });
const opPage = await desktop.newPage();
watch(opPage, "operator");
await opPage.goto(BASE + "/operator", { waitUntil: "domcontentloaded" });
await opPage.waitForTimeout(3800);
await opPage.waitForSelector("text=Boardings by hour", { timeout: 15000 }).catch(() => {});
await opPage.screenshot({ path: path.join(OUT, "07-operator-dashboard.png"), animations: "disabled" });
await desktop.close();
console.log("saved 07-operator-dashboard.png");

// ---- 8. How to ride guide (viewport: hero + first steps) ----
await go("/guide", 2400);
await page.waitForSelector("text=Never taken a bus?", { timeout: 15000 });
await page.waitForTimeout(800);
await shot("08-how-to-ride.png");

// ---- 9. Wallet after the purchase (full page, static nav) ----
await go("/wallet", 2800);
await page.waitForSelector("text=Available credits", { timeout: 15000 }).catch(() => {});
await page.waitForTimeout(900);
await shot("09-wallet.png", { fullPage: true, css: STATIC_NAV });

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
