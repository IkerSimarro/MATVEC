// Frame logic for scenes.html. render(t) sets every animated property from
// the time t in seconds, so any frame can be drawn on its own.
// window.DATA (build/data.json) and window.CAPTURE (build/capture.json) are
// set by render.js before the page loads.

const D = window.DATA;
const C = window.CAPTURE;
const $ = (id) => document.getElementById(id);
const fmt = (n) => Math.round(n).toLocaleString('en-US');

// Scene windows in seconds. Each fades in over FADE and out over FADE.
const SCENES = [
  ['hook', 0, 6.5], ['title', 6.5, 10.5], ['describe', 10.5, 19.5],
  ['physics', 19.5, 28.5], ['funnel', 28.5, 43.5], ['results', 43.5, 52],
  ['flight', 52, 57.2], ['end', 57.2, 60],
];
const FADE = 0.35;
window.DURATION = 60;
window.SCENES = SCENES;

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const p = (t, a, b) => clamp((t - a) / (b - a));
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const lerp = (a, b, x) => a + (b - a) * x;
function show(el, o, dy = 24, dx = 0) {
  el.style.opacity = o;
  el.style.transform = `translate(${(1 - o) * dx}px, ${(1 - o) * dy}px)`;
}

// ---- Build the elements that depend on the data -------------------------

// Hook: temperature scale from 200 K to 1000 K.
const SCALE = { lo: 200, hi: 1000, w: 1680 };
const xOf = (T) => ((T - SCALE.lo) / (SCALE.hi - SCALE.lo)) * SCALE.w;
for (let T = SCALE.lo; T <= SCALE.hi; T += 100) {
  const tick = document.createElement('div');
  tick.className = 'tick';
  tick.style.left = `${xOf(T)}px`;
  tick.textContent = `${T} K`;
  document.querySelector('#hook .scale').appendChild(tick);
}
const band = $('hook-band');
band.style.left = `${xOf(D.band_K[0])}px`;
band.style.width = `${xOf(D.band_K[1]) - xOf(D.band_K[0])}px`;
$('hook-bandlabel').style.left = `${xOf(D.band_K[0])}px`;
$('hook-bandlabel').textContent =
  `${D.band_K[0]}–${D.band_K[1]} K: model uncertainty, ±15 %`;

// 01: the component and its flight condition, as set in the bar.
const ENVELOPE = [
  ['Component', 'Leading edge', ''], ['Speed', 'Mach 3.2', ''], ['Altitude', '25', 'km'],
  ['Mass', '30,600', 'kg'], ['Peak load', '2.5', 'g'], ['Design life', fmt(D.lifetime_h), 'h'],
  ['Load case', 'Panel', 'strength-limited'],
];
const list = $('describe-list');
for (const [k, v, u] of ENVELOPE) {
  const row = document.createElement('div');
  row.className = 'row';
  row.innerHTML = `<span class="label">${k}</span><span class="v">${v}<small>${u}</small></span>`;
  list.appendChild(row);
}
const rows01 = [...list.children];

// 01: the app frame and its screenshots, scaled to the frame width.
const FRAME = { x: 660, y: 290, w: 1140 };
const s01 = FRAME.w / C.top_after.width;
const contentH = C.top_after.height * s01;
const frame = $('describe-frame');
Object.assign(frame.style, { left: `${FRAME.x}px`, top: `${FRAME.y}px`,
  width: `${FRAME.w}px`, height: `${contentH + 40}px` });
for (const id of ['img-before', 'img-after']) {
  $(id).style.width = `${C.top_after.width * s01}px`;
}
const inContent = (b) => ({ x: (b.x + b.width / 2 - C.top_after.x) * s01,
                            y: (b.y + b.height / 2 - C.top_after.y) * s01 });
const chipAt = inContent(C.chip_example);
const moreAt = inContent(C.more_button);
const startAt = { x: FRAME.w * 0.82, y: contentH * 0.95 };
$('describe-cap').style.left = `${FRAME.x}px`;
$('describe-cap').style.top = `${FRAME.y + contentH + 40 + 26}px`;
// The More inputs window opens over the frame, larger than the frame.
const sMore = 0.66;
const MORE = { x: FRAME.x + (FRAME.w - C.dialog.width * sMore) / 2, y: FRAME.y + 6 };
const more = $('img-more');
Object.assign(more.style, { left: `${MORE.x}px`, top: `${MORE.y}px`,
  width: `${C.dialog.width}px`, height: 'auto' });
$('describe-cap2').style.left = `${MORE.x}px`;
$('describe-cap2').style.top = `${MORE.y + C.dialog.height * sMore + 22}px`;
const focus = $('describe-focus');
Object.assign(focus.style, {
  left: `${MORE.x + (C.own_numbers.x - C.dialog.x) * sMore - 8}px`,
  top: `${MORE.y + (C.own_numbers.y - C.dialog.y) * sMore - 8}px`,
  width: `${C.own_numbers.width * sMore + 16}px`,
  height: `${C.own_numbers.height * sMore + 16}px` });

// 02: the models, then the ranking.
const MODELS = [
  ['Wall temperature', 'Recovery factor 1 at a stagnation point, 0.89 on a skin panel · Sutton–Graves from Mach 5',
   { n: D.wall_K, from: Math.round(D.ambient_K), unit: 'K' }],
  ['Required stress', '1.5 × (inertial + dynamic pressure) + thermal stress · 14 CFR 25.303',
   { n: D.top.sigma_req_MPa, from: 0, unit: 'MPa', note: `needed by ${D.top.name}` }],
  ['Creep over the design life',
   `Larson–Miller · catches alloys that survive one flight but not ${fmt(D.lifetime_h)} h`,
   { n: D.lifetime_h, from: 0, unit: 'h' }],
  ['Ranked by part mass', 'Ashby index for the load case · ρ/√σ for a strength-limited panel',
   { text: 'lightest first' }],
];
const rowsEl = $('physics-rows');
MODELS.forEach(([t, s, v], i) => {
  const row = document.createElement('div');
  row.className = 'prow';
  const val = v.text
    ? `<div class="val text">${v.text}</div>`
    : `<div class="val"><span class="n">${fmt(v.n)}</span><small>${v.unit}</small>`
      + (v.note ? `<span class="note">${v.note}</span>` : '') + '</div>';
  row.innerHTML = `<div class="num">0${i + 1}</div><div class="t">${t}</div>`
    + `<div class="s">${s}</div>${val}`;
  rowsEl.appendChild(row);
});
const rows02 = [...rowsEl.children];

// 03: the funnel grid and its steps.
const STEP = {
  filtered: { at: 1.3, color: '#9a9a92', strike: true,
              cap: 'Wrong class for a Mach 3 aircraft' },
  thermal: { at: 3.3, color: 'var(--fail)', strike: true,
             cap: `Too hot: temperature limit below ${D.wall_K} K` },
  density: { at: 5.3, color: 'var(--fail)', strike: true,
             cap: `Too heavy for an aircraft: over ${fmt(D.density_limit)} kg/m³` },
  creep: { at: 7.1, color: 'var(--fail)', strike: true,
           cap: `Fails creep over ${fmt(D.lifetime_h)} h` },
  marginal: { at: 8.7, color: 'var(--marginal)', strike: false,
              cap: 'Marginal: near a limit, or a ceramic composite below Mach 5' },
  viable: { at: 9.9, color: 'var(--viable)', strike: false, cap: 'Pass every check: viable' },
};
const ORDER = ['filtered', 'thermal', 'density', 'creep', 'marginal', 'viable'];
const nViable = D.viable.length;
$('funnel-big').innerHTML = `<b>${nViable}</b> of 97 come${nViable === 1 ? 's' : ''} out viable`;
$('funnel-chips').innerHTML = D.viable.map((n) => `<span class="chip">${n}</span>`).join('');
$('funnel-line').innerHTML =
  `Move it to a skin panel (${D.panel.wall_K} K) and <b>${D.panel.viable.length}</b> pass.`;
const grid = $('funnel-grid');
const cells = D.materials.map((m) => {
  const el = document.createElement('div');
  el.className = 'm';
  el.innerHTML = `${m.name}<i class="strike"></i>`;
  grid.appendChild(el);
  return { el, strike: el.querySelector('.strike'), step: m.step };
});

// 04: the first rows of the verification matrix (core/verification_matrix.py).
const matrix = $('matrix-table');
matrix.innerHTML = '<tr><th>Material</th><th>Requirement</th><th class="n">Required</th>'
  + '<th class="n">Actual</th><th class="n">Margin</th><th class="r">Result</th></tr>';
// The values exactly as the CSV holds them (one decimal); a stress margin
// is a margin of safety, the others are differences in the row's unit.
const csv = (n) => n.toLocaleString('en-US', { maximumFractionDigits: 1 });
const unitText = (u) => ` ${u}`;
const marginText = (row) => (row.Unit === 'MPa' ? row.Margin.toFixed(2)
  : `${row.Margin > 0 ? '+' : ''}${csv(row.Margin)}${unitText(row.Unit)}`);
for (const row of D.matrix) {
  const tr = document.createElement('tr');
  tr.innerHTML = `<td>${row.Material}</td><td>${row.Requirement}</td>`
    + `<td class="n">${csv(row.Required)}${unitText(row.Unit)}</td>`
    + `<td class="n">${csv(row.Actual)}${unitText(row.Unit)}</td>`
    + `<td class="n">${marginText(row)}</td>`
    + `<td class="r ${row.Result}">${row.Result}</td>`;
  matrix.appendChild(tr);
}
const rows04 = [...matrix.querySelectorAll('tr')].slice(1);

// 05: the temperature model against Concorde (VALIDATION.md, section 1).
$('flight-big').innerHTML = `${D.concorde.panel}<span>K</span>`;
$('flight-sub').innerHTML = 'MATVEC, Concorde skin panel at cruise<br>'
  + '<span class="pub">Published: 363–378 K along the aircraft</span>';
const FLIGHT = [
  ['Nose', 'stagnation point', `${D.concorde.stagnation} K`, '400 K', 'the limit it flew to'],
  ['Skin panel', 'turbulent boundary layer', `${D.concorde.panel} K`, '363–378 K', 'varies along the aircraft'],
];
const flight = $('flight-table');
for (const [where, sub, model, pub, pubSub] of FLIGHT) {
  const tr = document.createElement('tr');
  tr.innerHTML = `<td>${where}<small>${sub}</small></td><td class="n">${model}</td>`
    + `<td class="n">${pub}<small>${pubSub}</small></td>`;
  flight.appendChild(tr);
}
const rows05 = [...flight.querySelectorAll('tr')].slice(1);

// ---- Per-scene frame functions -------------------------------------------

function hook(lt) {
  const T = lerp(D.ambient_K, D.wall_K, ease(p(lt, 0.6, 3.0)));
  $('hook-n').textContent = fmt(T);
  $('hook-fill').style.width = `${xOf(T)}px`;
  const b = p(lt, 3.1, 3.6);
  band.style.opacity = b;
  $('hook-bandlabel').style.opacity = b;
  show($('hook-q'), ease(p(lt, 3.9, 4.5)));
}

function title(lt) {
  $('title-rule').style.width = `${1060 * ease(p(lt, 0.15, 0.85))}px`;
  show($('title-tag'), ease(p(lt, 0.45, 0.95)), 16);
  show($('title-stats'), ease(p(lt, 0.9, 1.4)), 16);
  show($('title-badge'), ease(p(lt, 1.35, 1.85)), 16);
}

function describe(lt) {
  rows01.forEach((r, i) => {
    show(r, ease(p(lt, 0.35 + i * 0.16, 0.7 + i * 0.16)), 0, -24);
    // The values flash when the example chip loads them into the bar.
    const flash = p(lt, 2.5, 2.8) * (1 - p(lt, 3.6, 4.2));
    r.querySelector('.v').style.color = flash > 0 ? 'var(--navy)' : '';
  });
  show(frame, ease(p(lt, 0.2, 0.7)), 30);
  $('img-after').style.opacity = ease(p(lt, 2.45, 2.85));
  // Cursor: to the example chip, click; to More inputs, click.
  let pos;
  if (lt < 3.6) {
    const k = ease(p(lt, 1.1, 2.3));
    pos = { x: lerp(startAt.x, chipAt.x, k), y: lerp(startAt.y, chipAt.y, k) };
  } else {
    const k = ease(p(lt, 3.6, 4.8));
    pos = { x: lerp(chipAt.x, moreAt.x, k), y: lerp(chipAt.y, moreAt.y, k) };
  }
  const cur = $('describe-cursor');
  const press = (lt > 2.35 && lt < 2.55) || (lt > 4.85 && lt < 5.05) ? 0.85 : 1;
  cur.style.left = `${pos.x - 6}px`;
  cur.style.top = `${pos.y - 4}px`;
  cur.style.transform = `scale(${press})`;
  cur.style.opacity = 1 - p(lt, 5.3, 5.6);
  const rip = $('describe-ripple');
  const r1 = p(lt, 2.4, 2.9), r2 = p(lt, 4.9, 5.4);
  const r = r1 > 0 && r1 < 1 ? r1 : r2;
  const at = r1 > 0 && r1 < 1 ? chipAt : moreAt;
  rip.style.left = `${at.x}px`;
  rip.style.top = `${at.y}px`;
  rip.style.opacity = r > 0 && r < 1 ? 1 - r : 0;
  rip.style.transform = `scale(${0.4 + r})`;
  // The window opens.
  const o = ease(p(lt, 5.0, 5.45));
  $('describe-backdrop').style.opacity = o;
  more.style.opacity = o;
  more.style.transform = `translateY(${(1 - o) * 30}px) scale(${sMore})`;
  focus.style.opacity = ease(p(lt, 6.0, 6.3));
  show($('describe-cap'), ease(p(lt, 0.8, 1.3)) * (1 - p(lt, 4.9, 5.1)), 10);
  show($('describe-cap2'), ease(p(lt, 5.6, 6.0)), 10);
}

function physics(lt) {
  rows02.forEach((r, i) => {
    const a = 0.5 + i * 1.5;
    show(r, ease(p(lt, a, a + 0.45)), 0, -30);
    const n = r.querySelector('.n');
    if (n) {
      const v = MODELS[i][2];
      n.textContent = fmt(lerp(v.from, v.n, ease(p(lt, a + 0.2, a + 1.1))));
    }
  });
}

function funnel(lt) {
  // Text widths, for the strike-through lines, once the grid is visible.
  for (const c of cells) if (!c.w) c.w = c.el.getBoundingClientRect().width;
  let removed = 0;
  let current = null;
  for (const step of ORDER) {
    const s = STEP[step];
    if (lt >= s.at) current = step;
    if (step !== 'viable') removed += D.counts[step] * ease(p(lt, s.at + 0.2, s.at + 0.6));
  }
  $('funnel-n').textContent = fmt(97 - removed);
  for (const c of cells) {
    const s = STEP[c.step];
    const k = p(lt, s.at, s.at + 0.3);
    c.el.style.color = k > 0 ? s.color : '';
    if (s.strike) {
      c.strike.style.background = s.color;
      c.strike.style.width = `${(c.w + 4) * ease(p(lt, s.at + 0.1, s.at + 0.5))}px`;
      c.el.style.opacity = 1 - 0.72 * ease(p(lt, s.at + 0.55, s.at + 0.95));
    } else if (c.step === 'marginal') {
      c.el.style.opacity = 1 - 0.45 * ease(p(lt, s.at + 0.55, s.at + 0.95));
    } else {
      c.el.style.fontWeight = k > 0.5 ? 600 : 400;
    }
  }
  const cap = $('funnel-cap');
  if (current) {
    const s = STEP[current];
    const n = current === 'viable' ? `${D.counts.viable} left` : `−${D.counts[current]}`;
    cap.innerHTML = `${s.cap}<span class="d" style="color:${s.color}">${n}</span>`;
    show(cap, ease(p(lt, s.at, s.at + 0.3)), 12);
  } else {
    cap.style.opacity = 0;
  }
  const res = $('funnel-result');
  res.style.opacity = ease(p(lt, 10.9, 11.4));
  show(res.querySelector('.big'), ease(p(lt, 11.0, 11.5)), 20);
  show(res.querySelector('.chips'), ease(p(lt, 11.4, 11.9)), 20);
  show(res.querySelector('.line'), ease(p(lt, 11.9, 12.4)), 20);
}

// Zoomed screenshot inside a card, panning from (x0, y0) to the far corner.
function pan(img, natW, natH, scale, k) {
  const w = natW * scale, h = natH * scale;
  const dx = Math.max(0, w - 1680), dy = Math.max(0, h - 610);
  img.style.width = `${natW}px`;
  img.style.transform = `translate(${-dx * k}px, ${-dy * k}px) scale(${scale})`;
}

function results(lt) {
  pan($('shot-table'), C.table.width, C.table.height, 1.45, ease(p(lt, 0.6, 2.9)));
  rows04.forEach((r, i) => { r.style.opacity = ease(p(lt, 3.3 + i * 0.12, 3.6 + i * 0.12)); });
  const cards = [['card-table', 0.2, 2.9], ['card-matrix', 2.95, 5.8], ['card-pdf', 5.85, 9.0]];
  for (const [id, a, b] of cards) {
    const inn = ease(p(lt, a, a + 0.45));
    const out = ease(p(lt, b - 0.3, b));
    const el = $(id);
    el.style.opacity = inn * (1 - out);
    el.style.transform = `translateX(${(1 - inn) * 60 - out * 60}px)`;
  }
  ['pdf-a', 'pdf-b', 'pdf-c'].forEach((id, i) => {
    const el = $(id);
    el.style.left = `${i * 560 + 80}px`;
    const o = ease(p(lt, 6.2 + i * 0.3, 6.65 + i * 0.3));
    el.style.opacity = o;
    el.style.transform = `translateY(${(1 - o) * 40}px) rotate(${(i - 1) * 1.2}deg)`;
  });
}

function flightData(lt) {
  show($('flight-big'), ease(p(lt, 0.25, 0.7)), 20);
  show($('flight-sub'), ease(p(lt, 0.6, 1.05)), 20);
  show(document.querySelector('#flight .note'), ease(p(lt, 1.6, 2.05)), 20);
  rows05.forEach((r, i) => { r.style.opacity = ease(p(lt, 0.9 + i * 0.35, 1.2 + i * 0.35)); });
  show($('flight-foot'), ease(p(lt, 2.5, 2.9)), 10);
}

function end(lt) {
  const els = document.querySelectorAll('#end > div');
  els.forEach((el, i) => show(el, ease(p(lt, 0.05 + i * 0.22, 0.45 + i * 0.22)), 18));
}

const FRAMES = { hook, title, describe, physics, funnel, results, flight: flightData, end };

window.render = function render(t) {
  for (const [id, a, b] of SCENES) {
    const el = $(id);
    const first = id === SCENES[0][0];
    const last = id === SCENES[SCENES.length - 1][0];
    const inn = first ? 1 : p(t, a, a + FADE);
    const out = last ? 0 : p(t, b - FADE, b);
    const o = t >= a && t < b + (last ? 1 : 0) ? inn * (1 - out) : 0;
    el.style.opacity = o;
    el.style.display = o > 0 ? 'block' : 'none';
    if (o > 0) FRAMES[id](t - a);
  }
};
window.render(0);
