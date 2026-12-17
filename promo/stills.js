// Render still frames at given times: node stills.js outdir t1 t2 ...
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [outDir, ...times] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('console', m => console.log('console:', m.text()));
  page.on('pageerror', e => console.log('pageerror:', e.message));
  await page.goto('file://' + path.join(__dirname, 'index.html'));
  await page.evaluate(() => window.ready);
  for (const t of times) {
    await page.evaluate(t => window.seek(t), parseFloat(t));
    await page.screenshot({ path: path.join(outDir, `still_${String(t).padStart(5, '0')}.png`) });
  }
  await browser.close();
})();
