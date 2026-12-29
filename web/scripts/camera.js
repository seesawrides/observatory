'use strict';

// Positive yaw puts newer days, which are nearer, to the right.
const HOME = {yaw: .34, pitch: .12, dist: 3.05, target: [-.07, .37, 0]};
const SWING = .5, TILT = .32;      // how far the view can turn away from home
const ROUND = 1.25, OVER = .5;     // and inside a day
const RAISED = .17;                // a day is seen from a little higher than the galaxy
const FOCAL = 1 / Math.tan(.36);
const camera = {...HOME, target: [...HOME.target]};
const goal = {...HOME, target: [...HOME.target]};
const lag = [0, 0, 0];             // what the view still has to cover to its target, in the galaxy's space
const aside = [0, 0];              // and how far aside a star still stands after a scroll opened it, as seen
const speed = {yaw: 0, pitch: 0, dist: 0, lag: [0, 0, 0], aside: [0, 0]};
let pan = null;                    // a flight, in which the view turns to its target as the distance closes
const view = new Float32Array(16);          // from the galaxy's space to the screen
const systemView = new Float32Array(16);    // from the space inside the picked day to the screen
let viewScale = [1, 1], axes = {right: [1, 0, 0], up: [0, 1, 0], back: [0, 0, 1]};

// While the goal is farther out than this, the picked day is being left and no longer holds the view.
const sunEdge = () => .8;
const OPENS = .92;                 // closer than this, a chosen star begins to show its sun
const visiting = () => pick >= 0 && goal.dist <= sunEdge();
const starAt = i => [live[i * 3], live[i * 3 + 1], live[i * 3 + 2]];

// Inside a day the view centres on its star. Closer in, it settles on whatever is being followed:
// the sun, a sector or a company.
const FULL_VIEW = .255;            // from here the whole system fills the screen
const following = {kind: 'sun', id: 0};
const closeness = () => smooth(FULL_VIEW, .085, camera.dist);
// How far the camera has come from one distance to another, even in scrolls.
const nearing = (far, near) => clamp(Math.log(far / camera.dist) / Math.log(far / near), 0, 1);

function follow(thing) {
  const {kind, id} = thing && thing.kind ? thing : {kind: 'sun', id: 0};
  if (following.kind === kind && following.id === id) return;
  retarget(() => Object.assign(following, {kind, id}));
}

function bodyAt({kind, id}) {
  if (!enough()) return [0, 0, 0];
  if (SLOW[kind]) { const w = worlds.find(world => world.kind === kind); return [w.x, w.y, w.z]; }
  if (kind === 'sector') return [planets[id].x, planets[id].y, planets[id].z];
  const company = kind === 'company' && crowd.of.get(id);
  return company && company.x !== undefined ? [company.x, company.y, company.z] : [0, sunHeight(), 0];
}

// From afar the sun stands exactly where its star was. Coming closer, it takes its place in the day:
// below the middle if the market fell, above it if it rose.
function systemOrigin() {
  const at = starAt(pick);
  at[1] -= enough() ? SCALE * sunHeight() * (1 - .9 * ease(nearing(1, FULL_VIEW))) : 0;
  return at;
}

function aim() {
  if (!visiting()) return goal.target;
  const star = starAt(pick), close = closeness();
  if (!close) return star;
  const origin = systemOrigin(), body = bodyAt(following);
  return star.map((v, j) => mix(v, origin[j] + SCALE * body[j], close));
}

// Change what the camera looks at without a jump. The leftover distance then fades
// to exactly zero, so a drifting star ends up in the exact centre.
function retarget(change) {
  change();
  pan = null;
  aside.fill(0); speed.aside.fill(0);
  aim().forEach((v, i) => { lag[i] = camera.target[i] - v; });
}

// The same for a journey that also goes nearer or farther. Turning in step with the distance keeps
// what is flown to moving steadily inwards on screen, and never out of the window first.
function fly(change) {
  retarget(change);
  if (Math.abs(Math.log(camera.dist / goal.dist)) > .25) pan = {from: camera.dist, to: goal.dist, lag: [...lag]};
}

// Measure distances from another place, with the camera and the picture staying as they are.
function measureFrom(place) {
  const {back} = axesNow(), pitch = lookPitch();
  for (const eye of [camera, goal]) {
    const far = Math.max(.05, eye.dist + eye.target.reduce((sum, v, j) => sum + (v - place[j]) * back[j], 0));
    if (eye === camera) speed.dist *= eye.dist / far;
    eye.target = eye.target.map((v, j) => v + back[j] * (eye.dist - far));
    eye.dist = far;
  }
  const tilt = pitch - lookPitch();
  camera.pitch += tilt; goal.pitch += tilt;
  retarget(() => {});
}

// Turn towards `home + delta`, giving way less and less towards the edge of the range.
function lean(value, delta, home, span) {
  const out = (value - home) / span;
  if (out * delta > 0) delta *= Math.max(0, 1 - out * out);
  return clamp(value + delta, home - span, home + span);
}

// One step of a critically damped spring: it has weight, and it never bounces.
// `gap` is the distance still to go; returns the new gap and speed.
function spring(gap, rate, pull, dt) {
  const push = rate + pull * gap, fade = Math.exp(-pull * dt);
  return [(gap + push * dt) * fade, (rate - pull * push * dt) * fade];
}

// The same for the distance, which also gathers way gently and never goes faster than CRUISE, so
// that a long journey is as even as a short one. In e-folds a second: 1.9 brings a thing nearly seven times closer each second.
const CRUISE = 1.9, GATHER = 6;
function travel(gap, rate, pull, dt) {
  const [near, wanted] = spring(gap, rate, pull, dt);
  if (Math.abs(wanted) <= Math.abs(rate) && Math.abs(wanted) <= CRUISE) return [near, wanted];
  const most = Math.sign(wanted) * Math.min(Math.abs(wanted), Math.abs(rate) + GATHER * dt, CRUISE);
  return most === wanted ? [near, wanted] : [gap + most * dt, most];
}

function still() {
  speed.yaw = speed.pitch = speed.dist = 0;
  speed.lag.fill(0);
}

function moveCamera(dt, pull) {
  for (const key of ['yaw', 'pitch']) {
    const [gap, rate] = spring(camera[key] - goal[key], speed[key], pull, dt);
    camera[key] = goal[key] + gap; speed[key] = rate;
  }
  const base = trip.on ? trip.base : camera.dist;
  const [gap, rate] = travel(Math.log(base / goal.dist), speed.dist, pull, dt);
  camera.dist = goal.dist * Math.exp(gap); speed.dist = rate;
  if (trip.on) { trip.base = camera.dist; camera.dist *= Math.exp(trip.pull); }
  if (pan && pan.to !== goal.dist) pan = null;
  const share = pan ? clamp((camera.dist - pan.to) / (pan.from - pan.to), 0, 1) : 0;
  const {right, up} = axesNow();
  for (const k of [0, 1]) [aside[k], speed.aside[k]] = spring(aside[k], speed.aside[k], Math.min(pull, 3), dt);
  camera.target = aim().map((v, i) => {
    if (pan) {
      speed.lag[i] = dt ? (pan.lag[i] * share - lag[i]) / dt : 0;
      lag[i] = pan.lag[i] * share;
    } else [lag[i], speed.lag[i]] = spring(lag[i], speed.lag[i], pull, dt);
    return v + lag[i] + camera.dist * (right[i] * aside[0] + up[i] * aside[1]);
  });
}

const sway = () => calm ? 0 : smooth(.5, .2, camera.dist) * (1 - closeness());
const lookYaw = () => camera.yaw + .05 * Math.sin(time * .045) * sway();
const lookPitch = () => camera.pitch + RAISED * ease(nearing(1.8, FULL_VIEW)) + .018 * Math.sin(time * .06 + 1) * sway();

function axesNow() {
  const yaw = lookYaw(), pitch = lookPitch();
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  return {right: [cy, 0, sy], up: [sp * sy, cp, -sp * cy], back: [-cp * sy, sp, cp * cy]};
}

function updateView(width, height) {
  // An upright window sees a little wider, so that the galaxy still fits.
  const aspect = width / height, fx = FOCAL / Math.max(aspect, 1) * clamp(.64 + .8 * (aspect - .72), .63, 1), fy = fx * aspect;
  axes = axesNow();
  const {right, up, back} = axes;
  // The whole day sits a little high, clear of the words below it.
  const raised = .075 * ease(nearing(1, FULL_VIEW)) * (1 - closeness());
  viewScale = [fx, fy];
  const look = (matrix, target, dist, near, far) => {
    const along = axis => -(axis[0] * target[0] + axis[1] * target[1] + axis[2] * target[2]);
    const a = (far + near) / (far - near), b = -2 * far * near / (far - near), w = dist - along(back);
    for (let j = 0; j < 3; j++) matrix.set([right[j] * fx, up[j] * fy - back[j] * raised, -back[j] * a, -back[j]], j * 4);
    matrix.set([along(right) * fx, along(up) * fy + w * raised, w * a + b, w], 12);
  };
  look(view, camera.target.map((v, j) => v + trip.glide[j]), camera.dist, Math.min(.02, camera.dist * .2), 60);
  if (pick < 0) return;
  const origin = systemOrigin(), dist = camera.dist / SCALE;
  look(systemView, camera.target.map((v, j) => (v - origin[j]) / SCALE + trip.at[j]), dist, Math.min(.1, dist * .1), 60);
}

// Page pixels of a point, or null when it is behind the camera.
function projectBy(m, x, y, z, nearest) {
  const w = m[3] * x + m[7] * y + m[11] * z + m[15];
  if (w < nearest) return null;
  return {x: ((m[0] * x + m[4] * y + m[8] * z + m[12]) / w + 1) / 2 * innerWidth,
          y: (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / w) / 2 * innerHeight, w};
}
const project = (x, y, z) => projectBy(view, x, y, z, .03);
const projectInside = (x, y, z) => projectBy(systemView, x, y, z, .06);
// How many page pixels a length covers at a distance.
const pixelsAt = (length, w) => length * viewScale[1] / w * innerHeight / 2;
