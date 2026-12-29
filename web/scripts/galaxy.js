'use strict';

const DEPTH = 2.6;

// Volatility across, depth below the peak downwards, time front to back (newest nearest).
const rest = new Float32Array(N * 3);
const traits = new Float32Array(N * 2);
DAYS.forEach((day, i) => {
  rest.set([(day[1] + 4.55) * 1.25 - .18 + (hash(i) - .5) * .06,
            .62 + day[2] * 1.45 + (hash(i + 9) - .5) * .06,
            (i / (N - 1) - .5) * DEPTH + (hash(i + 4) - .5) * .05], i * 3);
  traits.set([HEAT[i], hash(i + 3)], i * 2);
});

// Where every star is in this frame. Drawing, pointing, labels and the camera all read
// this one array, so what is drawn and what is picked cannot differ.
const live = new Float32Array(rest);
const BUD = [.05, .4, 0];

function moveStars(time, unfolded) {
  const t = time * .3;
  for (let i = 0, j = 0; i < N; i++, j += 3) {
    const x = rest[j], y = rest[j + 1], z = rest[j + 2], heat = HEAT[i], reach = .012 + .03 * heat * heat;
    live[j] = x + reach * (Math.sin(y * 3.1 + t + z * 2) + .5 * Math.sin(y * 7.3 - t * 1.7));
    live[j + 1] = y + reach * (Math.sin(x * 2.7 - t * 1.2 + z * 1.5) + .5 * Math.cos(x * 6.1 + t * 1.4));
    live[j + 2] = z;
  }
  if (unfolded >= 1) return;
  for (let i = 0, j = 0; i < N; i++, j += 3) {
    const out = 1 - Math.pow(1 - clamp(unfolded * 1.35 - traits[i * 2 + 1] * .35, 0, 1), 3);
    for (let k = 0; k < 3; k++) live[j + k] = mix(BUD[k], live[j + k], .25 + .75 * out);
  }
}

const liveBuffer = buffer(live, gl.DYNAMIC_DRAW);
const starLayout = layout([[liveBuffer, 3], [buffer(traits), 2]]);

// Distant dust is decoration only.
const DUST = 2600;
const specks = new Float32Array(DUST * 4);
for (let i = 0; i < DUST; i++) {
  const up = hash(i + 1.3) * 2 - 1, turn = hash(i + 2.7) * 6.283, r = 11 + hash(i + 5.1) * 6, flat = Math.sqrt(1 - up * up);
  specks.set([r * flat * Math.cos(turn), r * up, r * flat * Math.sin(turn), hash(i + 8.9)], i * 4);
}
const dustLayout = layout([[buffer(specks), 4]]);

// Specks that stream past between one day and the next. They are only there to show the movement.
const PASSING = 200;
const passing = new Float32Array(PASSING * 8);
for (let i = 0; i < PASSING * 2; i++) {
  const k = Math.floor(i / 2);
  passing.set([hash(k + 1.1), hash(k + 3.7), hash(k + 6.2), i % 2], i * 4);
}
const passingLayout = layout([[buffer(passing), 4]]);

// Sheets of gas, one per era: how many days gather at a spot, and how violent they were.
const BOUNDS = [-2, -1.5, 2.4, 1.2], ERAS = 5, GRID = 192;

// Marks every cell within 14 of a filled one along one axis, so empty sky can be skipped when drawing.
function widen(cells, stride) {
  const out = new Uint8Array(cells.length);
  cells.forEach((c, i) => {
    if (c < .02) return;
    const along = Math.floor(i / stride) % GRID;
    for (let k = -Math.min(14, along); k <= Math.min(14, GRID - 1 - along); k++) out[i + k * stride] = 1;
  });
  return out;
}

const sheets = Array.from({length: ERAS}, (_, era) => {
  const crowd = new Float32Array(GRID * GRID), violence = new Float32Array(GRID * GRID), reach = 13;
  for (let i = Math.floor(era * N / ERAS); i < Math.floor((era + 1) * N / ERAS); i++) {
    const x = (rest[i * 3] - BOUNDS[0]) / (BOUNDS[2] - BOUNDS[0]) * GRID;
    const y = (rest[i * 3 + 1] - BOUNDS[1]) / (BOUNDS[3] - BOUNDS[1]) * GRID;
    for (let v = Math.max(0, Math.floor(y - reach)); v < Math.min(GRID, y + reach); v++) {
      for (let u = Math.max(0, Math.floor(x - reach)); u < Math.min(GRID, x + reach); u++) {
        const weight = Math.exp(-((u - x) ** 2 + (v - y) ** 2) / 20);
        crowd[v * GRID + u] += weight;
        violence[v * GRID + u] += weight * HEAT[i];
      }
    }
  }
  const pixels = new Uint8Array(GRID * GRID * 4);
  const near = widen(widen(crowd, 1), GRID);
  crowd.forEach((c, i) => pixels.set([255 * (1 - Math.exp(-c / 22)), c ? 255 * violence[i] / c : 0, near[i] ? 255 : 0, 255], i * 4));
  return {gas: texture(GRID, GRID, pixels), first: era * N / ERAS, depth: ((era + .5) / ERAS - .5) * DEPTH, seed: era * .37};
});

// Clouds around single stars, for a chosen period and for views where the sheets are seen edge-on.
const MOST_PUFFS = 300;
const puffs = {places: null, traits: null, buffers: [buffer(new Float32Array(3)), buffer(new Float32Array(2))], days: []};
puffs.layout = layout([[puffs.buffers[0], 3], [puffs.buffers[1], 2]], 1);

// [heat, light] for each cloud. Violent ones glow more. Crowded ones share their light, so dense
// spots do not burn out.
function shareLight(items, placeOf, reach, heatOf, calmest, fiercest) {
  const places = items.map(placeOf);
  return new Float32Array(items.flatMap((item, k) => {
    const [x, y, z = 0] = places[k];
    let crowd = 0;
    for (const [u, v, w = 0] of places) crowd += Math.exp(-((u - x) ** 2 + (v - y) ** 2 + (w - z) ** 2) / (reach * reach));
    return [heatOf(item), Math.pow(crowd, -.72) * mix(calmest, fiercest, heatOf(item) ** 2)];
  }));
}

function choosePuffs(first, last) {
  const count = Math.min(MOST_PUFFS, last - first + 1);
  puffs.days = Array.from({length: count}, (_, k) => first + Math.floor((k + .5) / count * (last - first + 1)));
  puffs.places = new Float32Array(count * 3);
  puffs.traits = shareLight(puffs.days, i => [rest[i * 3], rest[i * 3 + 1], rest[i * 3 + 2]], .16, i => HEAT[i],
    ...(last - first < N - 1 ? [.7, 1.4] : [.4, 4.5]));
  refill(puffs.buffers[1], puffs.traits);
}

function movePuffs() {
  puffs.days.forEach((i, k) => {
    for (let j = 0; j < 3; j++) puffs.places[k * 3 + j] = live[i * 3 + j];
  });
  refill(puffs.buffers[0], puffs.places);
}
