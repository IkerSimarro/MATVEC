// Regenerate docs/img/hero.png, the README screenshot of the app.
//
// It opens the running app on its default example (Mach 3.2 leading edge) and
// captures the first screen at 1440 x 900, at 2x pixel density.
//
// Usage, from the repository root:
//   streamlit run app.py --server.headless true --client.toolbarMode viewer
//   node scripts/make_hero_screenshot.js [url]     # default http://localhost:8501
//
// Needs Node and the Playwright package with Chromium
// (npm install playwright && npx playwright install chromium).

const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const url = process.argv[2] || 'http://localhost:8501';
  const out = path.join(__dirname, '..', 'docs', 'img', 'hero.png');

  const browser = await chromium.launch();
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 2,
  });
  await page.goto(url, { waitUntil: 'networkidle' });
  // The results table is the last element on the first screen to render.
  await page.waitForSelector('[data-testid="stDataFrame"]', { timeout: 60000 });
  await page.waitForTimeout(3000);

  const errors = await page.locator('[data-testid="stException"]').count();
  if (errors > 0) {
    console.error(`The app shows ${errors} exception(s); no screenshot written.`);
    await browser.close();
    process.exit(1);
  }
  await page.screenshot({ path: out });
  await browser.close();
  console.log(`Wrote ${out}`);
})();
