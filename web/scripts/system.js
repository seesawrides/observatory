'use strict';

// One day as a solar system, standing exactly where its star stood. Distances here are in the
// system's own units; SCALE turns them into the galaxy's. Height is the move since the day before,
// distance from the sun is how loosely something moved with the market. Where a thing sits around
// its circle is not data, and its speed follows from distance alone, as in a real solar system.

const SCALE = .04;
const SUN = .25, PLANET = .085, BODY = .013;        // sizes, not data
const RINGS = [3.6, 4.15];
const WORLD = .13;                                  // the two far worlds of the slow economy
const LAST = PATH - 1;
const orbit = r => .13 * Math.pow(Math.max(r, .3), -1.5);

const system = {
  day: -1, day_: null,            // the day inside, and what is known of it
  now: null,                      // its paths and rings, ready to draw
  story: 9, again: -1,            // seconds since the day began to fall in, or since it was asked for again
  head: LAST, fallen: 1,          // how far along its path, and how far the companies have fallen
  open: 0, lit: 0, grow: 1, pace: 1,      // its sun, everything around the sun, how unfolded, how fast
};
const planets = SECTORS.map((_, i) => ({angle: 1.1 + i * 2.39996, x: 0, y: 0, z: 0, r: 1, heat: 0, lift: 0, w: 1}));
const rings = [{turn: 5.15, lift: 0}, {turn: 3.75, lift: 0}];

const blank = () => ({
  planets: SECTORS.map(() => ({r: new Float32Array(PATH), level: new Float32Array(PATH), heat: new Float32Array(PATH)})),
  alike: new Float32Array(P * P), market: new Float32Array(PATH), rings: [0, 1].map(() => new Float32Array(YEAR)),
  ringHeat: [0, 1].map(() => new Float32Array(YEAR)), fear: 15, heat: 0,
});

function fill(state, inside) {
  inside.planets.forEach((p, i) => {
    for (const what of ['r', 'level', 'heat']) state.planets[i][what].set(p[what]);
  });
  for (let i = 0; i < P; i++) for (let j = 0; j < P; j++) state.alike[i * P + j] = i === j ? 1 : inside.alike[i][j];
  state.market.set(inside.market);
  inside.rings.forEach((ring, k) => { state.rings[k].set(ring); state.ringHeat[k].set(inside.ringHeat[k]); });
  state.fear = inside.fear; state.heat = HEAT[inside.day];
}

// ---- the companies ----

const MOST = 600;
const crowd = {slots: [], of: new Map()};
const motes = new Float32Array(MOST * 4), moteTraits = new Float32Array(MOST * 3);
const moteBuffer = buffer(motes, gl.DYNAMIC_DRAW), moteTraitBuffer = buffer(moteTraits, gl.DYNAMIC_DRAW);
const moteLayout = layout([[moteBuffer, 4], [moteTraitBuffer, 3]], 1);
const EVERY = 4, MOST_CLOUDS = MOST / EVERY;
const clouds = new Float32Array(MOST_CLOUDS * 3), cloudTraits = new Float32Array(MOST_CLOUDS * 2);
const cloudBuffers = [buffer(clouds, gl.DYNAMIC_DRAW), buffer(cloudTraits, gl.DYNAMIC_DRAW)];
const cloudLayout = layout([[cloudBuffers[0], 3], [cloudBuffers[1], 2]], 1);

function setCrowd(inside) {
  const {count, who, move, bond} = inside.crowd;
  crowd.slots = Array.from({length: Math.min(count, MOST)}, (_, k) => ({
    id: who[k], angle: hash(who[k] + 5) * 6.2832 + turned(inside.day), seed: hash(who[k] + 900), late: hash(who[k] + 300),
    r: reach(bond[k] / 100) + (hash(who[k] + .7) - .5) * .02, move: move[k] / 1e4, x: 0, y: 0, z: 0}));
  crowd.of = new Map(crowd.slots.map(c => [c.id, c]));
}

function moveCrowd(flow) {
  const seen = smooth(LAST - 6, LAST - 1.5, system.head) * system.lit, grow = system.grow;
  crowd.slots.forEach((c, i) => {
    const drop = 1 - Math.pow(1 - clamp((system.fallen - c.late * .4) / .6, 0, 1), 3);
    c.angle += flow * orbit(c.r);
    const r = c.r * grow, y = c.move * drop * RISE * grow, heat = violence(c.move * drop);
    c.x = r * Math.cos(c.angle); c.y = y; c.z = -r * Math.sin(c.angle);
    motes.set([c.angle, r, y, heat], i * 4);
    moteTraits.set([c.seed, seen, grow], i * 3);
    if (i % EVERY === 0) {
      clouds.set([c.x, c.y, c.z], i / EVERY * 3);
      cloudTraits.set([heat, seen], i / EVERY * 2);
    }
  });
  refill(moteBuffer, motes); refill(moteTraitBuffer, moteTraits);
  refill(cloudBuffers[0], clouds); refill(cloudBuffers[1], cloudTraits);
}

// ---- the sectors, their paths, and the threads between those that moved alike ----

const FINE = 6, POINTS = LAST * FINE + 1, STRAND = POINTS + 2;
const TIE = 18, PAIR_COUNT = P * (P - 1) / 2;
const DASH = 14;                    // points to one figure of the slow economy
const DASHES = Object.values(SLOW).reduce((sum, {figures}) => sum + figures, 0);
const HOOP = 42;                    // points to the thin hoop around a far world
const strands = new Float32Array(
  (P * STRAND + PAIR_COUNT * (TIE + 2) + DASHES * (DASH + 2) + Object.keys(SLOW).length * (HOOP + 2)) * 6);
const strandBuffer = buffer(strands, gl.DYNAMIC_DRAW);
// Each piece is drawn between two points, and knows the point before and the point after them.
const strandLayout = layout([[strandBuffer, 4, 6, 6], [strandBuffer, 2, 6, 10], [strandBuffer, 4, 6, 12],
                             [strandBuffer, 2, 6, 16], [strandBuffer, 3, 6, 0], [strandBuffer, 3, 6, 18]], 1);

function curve(list, t) {
  const i = clamp(Math.floor(t), 0, list.length - 2), f = t - i;
  const a = list[Math.max(0, i - 1)], b = list[i], c = list[i + 1], d = list[Math.min(list.length - 1, i + 2)];
  return b + .5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)));
}
const straight = (list, t) => { const i = clamp(Math.floor(t), 0, list.length - 2); return mix(list[i], list[i + 1], t - i); };

function put(o, x, y, z, light, heat, width) {
  strands[o] = x; strands[o + 1] = y; strands[o + 2] = z; strands[o + 3] = light; strands[o + 4] = heat; strands[o + 5] = width;
}

const sunHeight = () => curve(system.now.market, system.head) * RISE * system.grow;

function movePlanets(dt, flow) {
  const {now, head, grow} = system;
  planets.forEach((me, i) => {
    const {r, level, heat} = now.planets[i], at = curve(r, head);
    me.angle += flow * orbit(at);
    me.r = at * grow; me.heat = straight(heat, head);
    me.x = me.r * Math.cos(me.angle); me.y = curve(level, head) * RISE * grow; me.z = -me.r * Math.sin(me.angle);
    me.lift += ((pointed.kind === 'sector' && pointed.id === i ? 1 : 0) - me.lift) * Math.min(1, dt * 7);
    let angle = me.angle, o = i * STRAND * 6;
    put(o, me.x, me.y, me.z, 0, 0, 1); o += 6;
    for (let k = 0; k < POINTS; k++, o += 6) {
      const t = Math.max(0, head - k / FINE), rr = curve(r, t), age = k / (POINTS - 1);
      if (k) angle -= .39 / FINE * Math.pow(rr, -1.5);
      const x = rr * grow * Math.cos(angle), y = curve(level, t) * RISE * grow, z = -rr * grow * Math.sin(angle);
      const clear = smooth(PLANET * grow * .95, PLANET * grow * 1.3, Math.hypot(x - me.x, y - me.y, z - me.z));
      put(o, x, y, z, clear * (head > k / FINE ? 1 : 0) * (.42 + .9 * me.lift) * Math.pow(1 - age, 1.7),
          straight(heat, t), mix(2.6, 1.2, age));
    }
    strands[o - 3] = 0;
    put(o, 0, 0, 0, 0, 0, 1);
  });
  // Threads sag towards the sun, and show only where the likeness is strong.
  const arrive = smooth(LAST - 1.5, LAST, head), low = sunHeight();
  let o = P * STRAND * 6;
  for (let i = 0; i < P; i++) for (let j = i + 1; j < P; j++) {
    const alike = Math.max(0, now.alike[i * P + j]), p = planets[i], q = planets[j], care = Math.max(p.lift, q.lift);
    const light = (.13 * Math.pow(alike, 7) + .55 * care * Math.pow(alike, 4)) * arrive;
    const cx = (p.x + q.x) * .3, cy = mix((p.y + q.y) / 2, low, .4), cz = (p.z + q.z) * .3;
    put(o, p.x, p.y, p.z, 0, 0, 1); o += 6;
    for (let k = 0; k < TIE; k++, o += 6) {
      const u = k / (TIE - 1), v = 1 - u;
      put(o, v * v * p.x + 2 * u * v * cx + u * u * q.x, v * v * p.y + 2 * u * v * cy + u * u * q.y,
          v * v * p.z + 2 * u * v * cz + u * u * q.z,
          light * (.45 + .55 * Math.abs(2 * u - 1)), mix(p.heat, q.heat, u), 1.1);
    }
    put(o, q.x, q.y, q.z, 0, 0, 1); o += 6;
  }
  moveWorlds(dt, o);
  refill(strandBuffer, strands);
}

// ---- the slow economy: inflation and growth, two far worlds ----

// Their height is a change in percent, as a sector's is, but over a year and not a day. Behind each
// lies its last year, one dash for each figure there is: twelve months, or four quarters. A dash is
// level, because nothing is known between one figure and the next, and only a hair joins them.
// A thin hoop tells the two from the sectors. They keep to the far side, swaying slowly, so that
// they are always in view and never in the way.
const TALL = 5;                     // height of a 100% change over a year
const worlds = Object.entries(SLOW).map(([kind, {figures}], i) => ({
  kind, figures, orbit: [5.2, 6][i], from: [2.2, 1.16][i], sway: i * 2.1,
  angle: 0, x: 0, y: 0, z: 0, heat: 0, lift: 0, shown: false}));

const ARC = 1.05;                   // how much of its circle a year covers
// The middle of one dash, k figures back from the newest.
function onDash(w, k) {
  const list = system.day_.slow[w.kind].list, a = w.angle - .055 - (k + .41) * ARC / w.figures, r = w.orbit * system.grow;
  return [r * Math.cos(a), list[list.length - 1 - k].value / 100 * TALL * system.grow, -r * Math.sin(a)];
}

function moveWorlds(dt, o) {
  const {grow} = system;
  for (const w of worlds) {
    const known = system.day_.slow[w.kind], r = w.orbit * grow;
    w.shown = !!known && system.lit > .02;
    w.lift += ((pointed.kind === w.kind ? 1 : 0) - w.lift) * Math.min(1, dt * 7);
    w.angle = w.from - HOME.yaw + .16 * Math.sin(time * .05 + w.sway);
    const list = known ? known.list : [], y = list.length ? list[list.length - 1].value / 100 * TALL * grow : 0;
    w.x = r * Math.cos(w.angle); w.y = y; w.z = -r * Math.sin(w.angle);
    w.heat = list.length ? list[list.length - 1].heat : 0;
    for (let k = 0; k < w.figures; k++) {
      const figure = list[list.length - 1 - k], size = ARC / w.figures, begin = w.angle - .055 - k * size;
      const level = figure ? figure.value / 100 * TALL * grow : 0, light = figure ? (.5 + .8 * w.lift) * mix(1, .3, k / w.figures) : 0;
      for (let j = -1; j <= DASH; j++, o += 6) {
        const a = begin - size * .82 * clamp(j / (DASH - 1), 0, 1);
        const joint = j < 0 ? k : k + 1, end = j < 0 || j === DASH;
        put(o, r * Math.cos(a), level, -r * Math.sin(a), !end ? light : joint && joint < list.length ? light * .22 : 0,
            figure ? figure.heat : 0, end ? 1.2 : 2.2);
      }
    }
    for (let j = -1; j <= HOOP; j++, o += 6) {
      const a = clamp(j / (HOOP - 1), 0, 1) * 6.2832, size = WORLD * 1.75 * grow;
      const across = size * Math.cos(a), deep = size * Math.sin(a);
      put(o, w.x + across, w.y - .3 * deep + .16 * across, w.z + .95 * deep,
          known && j >= 0 && j < HOOP ? .5 + .6 * w.lift : 0, w.heat, 1.4);
    }
  }
}

// ---- the outer rings ----

const bands = rings.map(() => new Float32Array(YEAR * 2 * 5));
const ringBuffers = bands.map(data => buffer(data, gl.DYNAMIC_DRAW));
const ringLayouts = ringBuffers.map(id => layout([[id, 4, 5, 0], [id, 1, 5, 4]]));
const RING_WIDTH = [.085, .10], SLIM = [1.3, 8.5], SWEEP = 6.0;        // SWEEP: how much of the circle a year covers

function laybands() {
  system.now.rings.forEach((heights, ring) => {
    const heat = system.now.ringHeat[ring], data = bands[ring];
    for (let k = 0; k < YEAR; k++) {
      const slope = (heights[Math.min(YEAR - 1, k + 1)] - heights[Math.max(0, k - 1)]) / 2 * (YEAR - 1) / SWEEP;
      for (const side of [0, 1]) data.set([1 - k / (YEAR - 1), heights[k], heat[k], side * 2 - 1, slope], (k * 2 + side) * 5);
    }
    refill(ringBuffers[ring], data);
  });
}

// A point on a ring, k sessions from its oldest end.
function onRing(ring, k) {
  const a = rings[ring].turn - (1 - k / (YEAR - 1)) * SWEEP, r = RINGS[ring] * system.grow;
  return [r * Math.cos(a), system.now.rings[ring][k] * system.grow, -r * Math.sin(a)];
}

// ---- opening a day, and going from one to the next ----

const FALL = 2.4, PLUNGE = 1.5;
const enough = () => hasInside && system.now !== null;
// The day has fallen into place, so its numbers can be told.
const arrived = () => !trip.on && system.head >= LAST - .02;

// Where things sit around the circle is not data. Each day has its own arrangement, always the same,
// so that no two suns look alike and a day looks like itself when one comes back.
const turned = day => hash(day + .5) * 6.2832;

// `falling`: whether the path of the days before is watched first, or only the day itself.
function openSystem(day, falling = true) {
  if (!hasInside) return;
  const same = system.day === day && system.now;
  system.day_ = readDay(day); system.day = day;
  if (same) return;
  system.now = blank();
  fill(system.now, system.day_);
  setCrowd(system.day_);
  planets.forEach((p, i) => { p.angle = 1.1 + i * 2.39996 + turned(day); });
  rings.forEach((ring, k) => { ring.turn = [5.15, 3.75][k] + (hash(day + k * 7 + 3.1) - .5) * 1.4; });
  system.again = -1;
  system.story = calm ? 99 : falling ? 0 : FALL;
  // The view cannot stay with a company that is not in this day: it draws back to the whole.
  if (following.kind === 'company' && !crowd.of.has(following.id)
      || system.day_.slow[following.kind] === null) {
    follow(null);
    goal.dist = Math.max(goal.dist, FULL_VIEW);
  }
  laybands();
}

// The day once more: everything goes back to where the close before had left it, and falls again.
const REWIND = .8, HELD = .35, AGAIN = 2.6;
function replayDay() {
  if (!enough()) return;
  if (system.again >= 0) { system.story = FALL + PLUNGE * system.fallen; system.again = -1; }   // falls into place from here
  else if (arrived()) system.again = 0;
}

// ---- the way from one star to the next ----

// Neighbouring days stand closer together than a day is wide, so the way between them is drawn
// longer than it is: out until the day folds into its sun, across to the next sun, and in again.
// Later days lie to the right. Days far apart also cross the real sky between them.
const trip = {
  on: false, u: 1, long: 1, day: -1, swapped: true,
  way: [0, 0, 0], start: [0, 0, 0], at: [0, 0, 0], rush: [0, 0, 0],   // in the system's units
  base: 1, pull: 0, from: 0, far: 0,                                 // how far back the view is drawn
  fold: 1, folded: 1, glide: [0, 0, 0], left: [0, 0, 0], moved: [0, 0, 0], slope: 0, other: null,
};
const FAR_ENOUGH = .47;             // from here one sun can be seen to leave as the other arrives
const sunOf = day => ({day, heat: HEAT[day], fear: recorded(ROWS.fear, SESSION_OF.get(DAYS[day][0])) / 100});

function setOff(here, day) {
  const between = starAt(here).map((v, j) => v - starAt(day)[j]);
  trip.left = trip.glide.map((v, j) => v + between[j]);
  trip.glide = [...trip.left];
  if (calm) { trip.glide.fill(0); return openSystem(day); }
  if (trip.on && !trip.swapped) {               // not there yet: only the destination changes
    trip.left = trip.left.map(v => v / Math.max(.05, 1 - path(trip.u, trip.slope)));
    trip.day = day; trip.other = sunOf(day);
    return;
  }
  const {right, up, back} = axesNow(), wide = goal.dist > .1 ? goal.dist : FULL_VIEW;
  const long = Math.min(14, 1.5 + 2 * wide * Math.max(innerWidth / innerHeight, 1) / FOCAL / SCALE);
  const over = clamp(-between[1] * 5, -.22, .22), side = day > here ? 1 : -1;
  trip.way = right.map((v, j) => long * (side * v + over * up[j] - .2 * back[j]));
  const rush = trip.on ? trip.rush.reduce((sum, v, j) => sum + v * trip.way[j], 0) / (long * long) : 0;
  if (!trip.on) { trip.base = camera.dist; trip.at.fill(0); trip.pull = 0; trip.fold = 1; }
  trip.start = [...trip.at]; trip.from = trip.pull; trip.folded = trip.fold;
  trip.far = Math.max(.2, Math.log(FAR_ENOUGH / goal.dist));
  // Longer from deep inside, and across years.
  trip.long = 1.7 + .3 * Math.max(0, trip.far - .7) + .6 * Math.min(1, Math.hypot(...between));
  trip.slope = clamp(rush * trip.long, 0, 2.5);
  Object.assign(trip, {on: true, swapped: false, u: 0, day, other: sunOf(day)});
}

// From 0 to 1, starting at a given speed and ending at rest.
const path = (u, slope) => u * (1 - u) * (1 - u) * slope + u * u * (3 - 2 * u);

function moveTrip(dt) {
  trip.rush.fill(0);
  if (!trip.on) return;
  trip.u = Math.min(1, trip.u + dt / trip.long);
  const {u} = trip, gone = path(u, trip.slope), was = trip.at;
  if (u >= .48 && !trip.swapped) {
    trip.swapped = true;
    trip.other = sunOf(system.day);
    was.forEach((v, j) => { was[j] = v - trip.way[j]; });
    openSystem(trip.day, false);
  }
  trip.at = trip.way.map((v, j) => trip.start[j] + (v - trip.start[j]) * gone - (trip.swapped ? v : 0));
  trip.rush = trip.at.map((v, j) => dt ? (v - was[j]) / dt : 0);
  trip.moved = trip.moved.map((v, j) => v + trip.at[j] - was[j]);
  trip.glide = trip.left.map(v => v * (1 - gone));
  trip.pull = u < .5 ? mix(trip.from, trip.far, ease(2 * u)) : trip.far * (1 - ease(2 * u - 1));
  trip.fold = Math.max(.02, u < .48 ? trip.folded * (1 - ease(u / .48)) : ease(clamp((u - .48) / .47, 0, 1)));
  if (u >= 1) Object.assign(trip, {on: false, other: null, pull: 0, fold: 1, at: [0, 0, 0], glide: [0, 0, 0]});
}

function moveSystem(dt) {
  moveTrip(dt);
  if (!enough() || pick < 0) return;
  if (system.again >= 0) {
    system.again += dt;
    const back = ease(clamp(system.again / REWIND, 0, 1)), on = clamp((system.again - REWIND - HELD) / AGAIN, 0, 1);
    system.fallen = system.again < REWIND + HELD ? 1 - back : on;
    system.head = LAST - Math.pow(1 - system.fallen, 3);
    if (on >= 1) system.again = -1;
  } else {
    // The day waits to be seen before it falls.
    if (system.story < FALL + PLUNGE && (system.lit > .45 || system.story > 0 && system.story !== FALL)) system.story += dt;
    const u = clamp(system.story / FALL, 0, 1), v = clamp((system.story - FALL) / PLUNGE, 0, 1);
    system.head = u < 1 ? mix(LAST - 10, LAST - 1, .35 * u + .65 * ease(u)) : LAST - 1 + (1 - Math.pow(1 - v, 3));
    system.fallen = v;
  }
  // Close up things pass by near at hand, so they go more slowly.
  system.pace += ((NEAR[pointed.kind] ? .08 : mix(1, .3, closeness())) - system.pace) * Math.min(1, dt * 5);
  const flow = dt * system.pace * (calm ? .15 : 1);
  rings.forEach((ring, i) => {
    ring.turn += dt * (calm ? .15 : 1) * orbit(RINGS[i]) * 1.2;
    ring.lift += ((pointed.kind === ['rupee', 'rate'][i] ? 1 : 0) - ring.lift) * Math.min(1, dt * 6);
  });
  movePlanets(dt, flow);
  moveCrowd(flow);
}
