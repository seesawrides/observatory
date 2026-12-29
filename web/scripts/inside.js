'use strict';

// Reads what lies inside one day from the packed arrays (see day_systems.py).

const NONE = -32768;
const PATH = 23;                    // sessions of history behind each planet
const YEAR = 250;                   // sessions once around the outer rings
const SECTORS = SYSTEMS.sectors, P = SECTORS.length;
const SESSIONS = SYSTEMS.sessions, SESSION_OF = new Map(SESSIONS.map((date, i) => [date, i]));
const COMPANIES = SYSTEMS.companies, COUNTS = SYSTEMS.counts;
const hasInside = COUNTS.length === N;

const unpack = text => Uint8Array.from(atob(text), c => c.charCodeAt(0)).buffer;
const SERIES = new Int16Array(unpack(SYSTEMS.series)), PAIRS = new Int8Array(unpack(SYSTEMS.pairs));
const ROWS = {market: 0, move: 1, bound: 1 + P, fear: 1 + 2 * P, rupee: 2 + 2 * P, rate: 3 + 2 * P};
const recorded = (row, session) => {
  const v = session < 0 ? NONE : SERIES[row * SESSIONS.length + session];
  return v === NONE ? null : v;
};

// The slow economy: every figure since just before the first day, with the month it begins in, the
// day it came out, and whether that was years later, in a series worked out again.
// `figures` make a year, `months` is how long one lasts.
const SLOW = {inflation: {figures: 12, months: 1}, growth: {figures: 4, months: 3}};
for (const kind in SLOW) SLOW[kind].list = ((SYSTEMS.slow || {})[kind] || []).map(([from, value, published, again], k, all) => ({
  from, value, published, again, heat: 1 - Math.exp(-Math.abs(value - all[Math.max(0, k - 1)][1]) / 4)}));

// The last year of figures, up to the month or quarter the day itself lies in. After the newest
// figure there is, that one is held. `ago` is the same figure a year before.
function slowOn(date, {list, figures, months}) {
  let k = list.length - 1;
  while (k >= 0 && list[k].from > date.slice(0, 7)) k--;
  if (k < 0) return null;
  const at = month => Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7));
  return {list: list.slice(Math.max(0, k - figures + 1), k + 1), ago: k >= figures ? list[k - figures].value : null,
          held: at(date) - at(list[k].from) >= months};
}

// The crowd stays as text, and only the day being looked at is decoded.
const CROWD = document.getElementById('crowd').firstChild;
const CROWD_AT = [0];
COUNTS.forEach((n, i) => CROWD_AT.push(CROWD_AT[i] + Math.ceil(n * 5 / 3) * 4));

function readCrowd(day) {
  const n = COUNTS[day], block = unpack(CROWD.substringData(CROWD_AT[day], CROWD_AT[day + 1] - CROWD_AT[day]));
  return {count: n, who: new Uint16Array(block, 0, n), move: new Int16Array(block, 2 * n, n), bond: new Int8Array(block, 4 * n, n)};
}

// ---- how numbers become places. The same for every day, so days can be compared ----

const RISE = 3.2;                                                      // height of a 100% move
const reach = bound => .5 + 2 * Math.sqrt(2 * (1 - Math.min(bound, .99)));  // how far apart two moved
const violence = move => 1 - Math.exp(-Math.abs(move) / .06);
const RUPEE_FALL = 4.5, RATE_STEP = 45;                                // the slow economy, drawn taller

// Streams are softened for the eye; the last point, which is the day itself, stays exact.
function soften(list) {
  const end = list.length - 1;
  return list.map((v, k) => {
    if (k === end) return v;
    let sum = 0, weight = 0;
    for (let i = Math.max(0, k - 4); i <= Math.min(end - 1, k + 4); i++) {
      const w = Math.exp(-((i - k) ** 2) / 6);
      sum += w * list[i]; weight += w;
    }
    return sum / weight;
  });
}

// Gaps in a path are bridged from the later side, for drawing only.
function bridged(list) {
  for (let k = list.length - 1, known = 0; k >= 0; k--) list[k] === null ? list[k] = known : known = list[k];
  return list;
}

// Where something stood on each session of the path, measured from the close before the day.
function levels(moves) {
  const out = Array(moves.length).fill(0);
  out[out.length - 1] = moves[moves.length - 1];
  for (let k = moves.length - 2, level = 0; k >= 0; k--) { out[k] = level; level = (1 + level) / (1 + moves[k]) - 1; }
  return out;
}

const cache = new Map();
function readDay(day) {
  if (cache.has(day)) return cache.get(day);
  const s = SESSION_OF.get(DAYS[day][0]);
  const path = (row, scale) => bridged(Array.from({length: PATH}, (_, k) => {
    const v = recorded(row, s - PATH + 1 + k);
    return v === null ? null : v / scale;
  }));
  const market = path(ROWS.market, 1e4), crowd = readCrowd(day);
  const planets = SECTORS.map((_, i) => {
    const moves = path(ROWS.move + i, 1e4), bound = path(ROWS.bound + i, 1e3);
    return {move: moves[PATH - 1], bound: bound[PATH - 1], sinceTwo: recorded(ROWS.move + i, s - 1) === null,
            r: soften(bound.map(reach)), level: soften(levels(moves)), heat: moves.map(violence)};
  });
  const alike = SECTORS.map(() => []);
  for (let i = 0, k = day * P * (P - 1) / 2; i < P; i++) for (let j = i + 1; j < P; j++, k++) alike[i][j] = alike[j][i] = PAIRS[k] / 100;
  // Oldest first, today last.
  const year = (row, scale) => bridged(Array.from({length: YEAR}, (_, k) => {
    const v = recorded(row, s - YEAR + 1 + k);
    return v === null ? null : v / scale;
  }));
  const rupee = year(ROWS.rupee, 100), rate = year(ROWS.rate, 100), now = YEAR - 1;
  // A ring with nothing recorded is not drawn.
  const known = [ROWS.rupee, ROWS.rate].map(row => recorded(row, s) !== null);
  const made = {
    day, planets, alike, crowd, rupee, rate, known,
    slow: Object.fromEntries(Object.entries(SLOW).map(([kind, series]) => [kind, slowOn(DAYS[day][0], series)])),
    market: levels(market), move: market[PATH - 1], fear: recorded(ROWS.fear, s) / 100,
    up: crowd.move.reduce((n, move) => n + (move > 0), 0),
    rings: [soften(rupee.map(v => known[0] ? (rupee[now] / v - 1) * RUPEE_FALL : 0)),         // above today where the rupee was stronger
            rate.map(v => (v - rate[now]) / 100 * RATE_STEP)],
    ringHeat: [soften(rupee.map((v, k) => k && known[0] ? clamp(Math.abs(v / rupee[k - 1] - 1) / .012, 0, 1) : 0)), rate.map(() => .2)],
  };
  cache.set(day, made);
  if (cache.size > 12) cache.delete(cache.keys().next().value);
  return made;
}
