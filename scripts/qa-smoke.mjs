// Quick browser smoke check for TransitHub. Usage: node scripts/qa-smoke.mjs [url]
import pw from "../.tools/node_modules/playwright-core/index.js";
const { chromium } = pw;

const BASE = process.argv[2] || "http://127.0.0.1:8000";
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const browser = await chromium.launch({ executablePath: CHROME, headless: true });
const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on("console", (m) => {
  if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errors.push(`console: ${m.text()}`);
});
const paths = ["/", "/routes", "/routes/lp1", "/routes/lc1", "/map", "/operators/polokwane-metro", "/guide", "/alerts", "/wallet", "/profile", "/book/lp1", "/driver", "/operator", "/admin"];
for (const p of paths) {
  errors.length = 0;
  try {
    await page.goto(BASE + p, { waitUntil: "domcontentloaded", timeout: 15000 });
    await page.waitForTimeout(1800);
    const title = await page.title();
    const h = await page.evaluate(() => document.body.innerText.slice(0, 120).replace(/\s+/g, " "));
    console.log(`${p}  [${title}]  ${h}`);
    if (errors.length) console.log("   ERRORS:", errors.slice(0, 4).join(" | "));
  } catch (e) {
    console.log(`${p}  FAILED: ${e.message}`);
  }
}
await browser.close();

