// Quick browser smoke check used by the Lead during integration.
// Usage: node scripts/qa-smoke.mjs [url]
import pw from "../.tools/node_modules/playwright-core/index.js";
const { chromium } = pw;

const BASE = process.argv[2] || "http://127.0.0.1:5173";
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

const browser = await chromium.launch({ executablePath: CHROME, headless: true });
const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on("console", (m) => {
  if (m.type() === "error") errors.push(`console: ${m.text()}`);
});

for (const path of ["/", "/routes", "/routes/jm1", "/map", "/guide", "/alerts", "/wallet", "/profile", "/driver", "/driver/trip/t-jm1-01", "/operator", "/book/jm1"]) {
  errors.length = 0;
  try {
    await page.goto(BASE + path, { waitUntil: "domcontentloaded", timeout: 15000 });
    await page.waitForTimeout(1800);
    const title = await page.title();
    const h = await page.evaluate(() => document.body.innerText.slice(0, 150).replace(/\s+/g, " "));
    console.log(`${path}  [${title}]  ${h}`);
    if (errors.length) console.log("   ERRORS:", errors.slice(0, 4).join(" | "));
  } catch (e) {
    console.log(`${path}  FAILED: ${e.message}`);
  }
}
await browser.close();
