// Capture the app screenshots used by the promo video (scripts/promo/).
//
// Opens the running app, loads examples and opens views the way a visitor
// would, and saves sharp (2x) crops plus their positions to build/.
//
// Usage, from the repository root:
//   streamlit run app.py --server.headless true --client.toolbarMode viewer
//   node scripts/promo/capture_app.js [url]      # default http://localhost:8501

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT = path.join(__dirname, 'build');
const RESULTS = '[data-testid="stMetric"]';

async function settle(page) {
  // Streamlit shows a status widget while a run is in progress.
  await page.waitForTimeout(600);
  await page.waitForFunction(
    () => !document.querySelector('[data-testid="stStatusWidget"]'),
    null, { timeout: 60000 });
  await page.waitForTimeout(900);
}

async function box(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  return locator.boundingBox();
}

// Screenshot the page region spanning `top` to `bottom` (inclusive), full
// content width, with `pad` pixels around it. Returns the clip used.
async function region(page, name, top, bottom, pad = 16) {
  const a = await box(page, top);
  const b = await bottom.boundingBox();
  const clip = {
    x: 40, y: Math.max(0, a.y - pad),
    width: page.viewportSize().width - 80,
    height: b.y + b.height - a.y + 2 * pad,
  };
  await page.screenshot({ path: path.join(OUT, `${name}.png`), clip });
  return clip;
}

(async () => {
  const url = process.argv[2] || 'http://localhost:8501';
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({
    viewport: { width: 1600, height: 1400 },
    deviceScaleFactor: 2,
  });
  const meta = {};
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForSelector(RESULTS, { timeout: 60000 });
  await settle(page);

  const chips = page.locator('[data-testid="stButtonGroup"]');
  const kicker = page.locator('.kicker');
  const metrics = page.locator('[data-testid="stMetric"]').first();

  // 1. Concorde loaded, then SR-71: the chip click in the video.
  await chips.getByText('Concorde', { exact: true }).click();
  await settle(page);
  meta.top_concorde = await region(page, 'top_concorde', kicker, metrics);
  await chips.getByText('SR-71 Blackbird', { exact: true }).click();
  await settle(page);
  meta.top_sr71 = await region(page, 'top_sr71', kicker, metrics);
  meta.chip_sr71 = await chips.getByText('SR-71 Blackbird', { exact: true }).boundingBox();
  meta.more_button = await page.locator('.st-key-open_more_inputs').boundingBox();

  // 2. The More inputs window.
  await page.getByRole('button', { name: /More inputs/ }).click();
  const dialog = page.locator('[role="dialog"]');
  await dialog.waitFor();
  await page.waitForTimeout(800);
  await dialog.screenshot({ path: path.join(OUT, 'more_inputs.png') });
  meta.dialog = await dialog.boundingBox();
  meta.lifetime_box = await page.locator('.st-key-design_lifetime_hours').boundingBox();
  await page.keyboard.press('Escape');
  await dialog.waitFor({ state: 'detached' });
  await settle(page);

  // 3. The materials table with its coloured Status column.
  const show = page.getByText('Show', { exact: true }).first();
  const table = page.locator('[data-testid="stDataFrame"]').first();
  meta.table = await region(page, 'table', show, table);

  // 4. "Why this verdict?" for the first material.
  const why = page.locator('.st-key-explain_material');
  const whyText = page.locator('[data-testid="stMarkdownContainer"]')
    .filter({ hasText: 'Creep over' }).last();
  meta.why = await region(page, 'why', why, whyText, 20);

  // 5. Trade-offs tab: Pareto front and the neighbours table.
  await page.getByRole('tab', { name: 'Trade-offs' }).click();
  await page.waitForTimeout(1200);
  const front = page.getByRole('heading', { name: 'Pareto front' });
  const neighbours = page.locator('[data-testid="stDataFrame"]')
    .filter({ has: page.getByText('Instead of') });
  const tradeTables = page.locator('[data-testid="stTabs"] [data-testid="stDataFrame"]');
  const last = (await neighbours.count()) ? neighbours.first() : tradeTables.nth(1);
  meta.tradeoffs = await region(page, 'tradeoffs', front, last);

  const errors = await page.locator('[data-testid="stException"]').count();
  fs.writeFileSync(path.join(OUT, 'capture.json'), JSON.stringify(meta, null, 2));
  await browser.close();
  if (errors) {
    console.error(`The app shows ${errors} exception(s).`);
    process.exit(1);
  }
  console.log(`Wrote screenshots to ${OUT}`);
})();
