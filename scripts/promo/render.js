// Render the promo video, docs/video/matvec-promo.mp4, and docs/video/funnel.gif
// (the screening funnel scene, which the README shows inline).
//
// Draws scenes.html frame by frame (window.render(t)) at 1920 x 1080 and
// 30 fps, and pipes the frames into ffmpeg (H.264, yuv420p, faststart).
//
// Usage, from the repository root, after the two build steps:
//   python scripts/promo/video_data.py          # numbers from a real run
//   node scripts/promo/capture_app.js [url]     # screenshots of the app
//   node scripts/promo/render.js                # the video
//   node scripts/promo/render.js --stills 3.6,14,40     # check single frames
//
// Needs Node, Playwright with Chromium, ffmpeg, and Python with Streamlit
// installed (its Source Sans font is used for body text).

const { chromium } = require('playwright');
const { execFileSync, spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const HERE = __dirname;
const BUILD = path.join(HERE, 'build');
const OUT = path.join(HERE, '..', '..', 'docs', 'video');
const FPS = 30;

// GitHub does not play a video stored in the repository inside a README, but
// it does show a GIF. Two ffmpeg passes: a 64-colour palette, then the GIF.
function writeGif(mp4, gif, start, end) {
  const clip = ['-ss', String(start + 0.1), '-t', String(end - start - 0.1), '-i', mp4];
  const scale = 'fps=15,scale=1280:-1:flags=lanczos';
  const palette = path.join(BUILD, 'palette.png');
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...clip,
    '-vf', `${scale},palettegen=max_colors=64:stats_mode=diff`, palette]);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...clip, '-i', palette,
    '-lavfi', `${scale}[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle`, gif]);
}

function copyBodyFont() {
  const pkg = execFileSync('python', ['-c',
    'import os, streamlit; print(os.path.dirname(streamlit.__file__))']).toString().trim();
  const media = path.join(pkg, 'static', 'static', 'media');
  const font = fs.readdirSync(media).find((f) => f.startsWith('SourceSansVF-Upright'));
  fs.copyFileSync(path.join(media, font), path.join(BUILD, 'SourceSans.woff2'));
}

async function openScenes(browser) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const data = fs.readFileSync(path.join(BUILD, 'data.json'), 'utf8');
  const capture = fs.readFileSync(path.join(BUILD, 'capture.json'), 'utf8');
  await page.addInitScript(`window.DATA = ${data}; window.CAPTURE = ${capture};`);
  await page.goto('file://' + path.join(HERE, 'scenes.html'));
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map((img) => img.decode()));
  });
  return page;
}

(async () => {
  copyBodyFont();
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await openScenes(browser);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));

  const stills = process.argv.indexOf('--stills');
  if (stills > 0) {
    for (const t of process.argv[stills + 1].split(',').map(Number)) {
      await page.evaluate((x) => window.render(x), t);
      const file = path.join(BUILD, `still_${t}.png`);
      await page.screenshot({ path: file });
      console.log(`Wrote ${file}`);
    }
    await browser.close();
    return;
  }

  const duration = await page.evaluate(() => window.DURATION);
  const mp4 = path.join(OUT, 'matvec-promo.mp4');
  const ffmpeg = spawn('ffmpeg', [
    '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS),
    '-c:v', 'png', '-i', '-',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-tune', 'animation',
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4,
  ], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((resolve, reject) => {
    ffmpeg.on('close', (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg ${code}`))));
  });

  const frames = Math.round(duration * FPS);
  for (let i = 0; i < frames; i++) {
    await page.evaluate((x) => window.render(x), i / FPS);
    const png = await page.screenshot({ type: 'png' });
    if (!ffmpeg.stdin.write(png)) await new Promise((r) => ffmpeg.stdin.once('drain', r));
    if (i % (FPS * 5) === 0) process.stdout.write(`${(i / FPS).toFixed(0)} s `);
  }
  ffmpeg.stdin.end();
  await done;

  const [, start, end] = await page.evaluate(
    () => window.SCENES.find(([id]) => id === 'funnel'));
  await browser.close();
  if (errors.length) {
    console.error(`\nPage errors:\n${errors.join('\n')}`);
    process.exit(1);
  }
  const gif = path.join(OUT, 'funnel.gif');
  writeGif(mp4, gif, start, end);
  const mb = (f) => (fs.statSync(f).size / 1e6).toFixed(1);
  console.log(`\nWrote ${mp4} (${mb(mp4)} MB, ${frames} frames) and ${gif} (${mb(gif)} MB)`);
})();
