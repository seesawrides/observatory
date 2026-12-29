'use strict';

const $ = id => document.getElementById(id);
const PERIODS = [
  ['All time', 0, N - 1],
  ['2013 slide', '2013-05', '2013-10'], ['2020 crash', '2020-02', '2020-07'],
  ['2012–14', '2012', '2015'], ['2015–19', '2015', '2020'],
  [`2020–${DAYS[N - 1][0].slice(2, 4)}`, '2020', null],
  ['Last year', `${Number(DAYS[N - 1][0].slice(0, 4)) - 1}${DAYS[N - 1][0].slice(4)}`, null],
].map(([name, from, to]) => ({name, first: typeof from === 'number' ? from : indexOn(from),
                              last: typeof to === 'number' ? to : to ? indexOn(to) - 1 : N - 1}))
  .filter(p => p.last >= p.first);    // only stretches the record reaches

const pointer = {x: 0, y: 0, over: false, moved: false};
const touches = new Map();
let dragged = 0, pinch = 0, pressed = -1, swallow = false;
let onWords = false;                // the pointer rests on a button, a year or the finder

function setText(element, text) { if (element.textContent !== text) element.textContent = text; }

// ---- where to go ----

// Any sign of life. If the camera was slowly drifting home, it stays where it is.
function wake() {
  idle = 0;
  if (!drifting) return;
  drifting = false;
  still();
  retarget(() => Object.assign(goal, {yaw: camera.yaw, pitch: camera.pitch, dist: camera.dist, target: [...camera.target]}));
}

function frame(period) {
  if (period.first === 0 && period.last === N - 1) return {...HOME, target: [...HOME.target]};
  const middle = [0, 0, 0], count = period.last - period.first + 1;
  for (let i = period.first; i <= period.last; i++) for (let j = 0; j < 3; j++) middle[j] += rest[i * 3 + j] / count;
  let radius = 0;
  for (let i = period.first; i <= period.last; i++) {
    radius = Math.max(radius, Math.hypot(rest[i * 3] - middle[0], rest[i * 3 + 1] - middle[1], rest[i * 3 + 2] - middle[2]));
  }
  return {yaw: HOME.yaw, pitch: HOME.pitch, dist: clamp(radius * 2.1, 1.3, HOME.dist), target: middle};
}

let period = PERIODS[0];            // the chosen stretch of time
let framed = frame(period);         // its view, and the farthest one can stand
let back = null;                    // the view to return to on leaving a day
const farthest = () => framed.dist * 1.06;

function choose(next) {
  period = next; first = next.first; last = next.last;
  framed = frame(next);
  choosePuffs(first, last);
  for (const button of $('periods').children) button.classList.toggle('on', button.textContent === next.name);
}

const yearPeriod = year => ({name: String(year), first: indexOn(String(year)), last: indexOn(String(year + 1)) - 1});

function visit(next) {
  wake();
  building = false; dropAim();
  choose(next);
  fly(() => Object.assign(goal, frame(next)));
}
const goHome = () => { closeFinder(); visit(PERIODS[0]); };

// `from` is the view to return to afterwards.
function enter(i, from = {dist: goal.dist, target: [...goal.target]}) {
  building = false; hover = -1; visited = true;
  // A day outside the chosen stretch is left to all of time, not to a view of that stretch.
  if (i < first || i > last) { choose(PERIODS[0]); from = framed; }
  if (!visiting()) back = {...from, dist: Math.max(from.dist, sunEdge() * 1.6)};
  retarget(() => { pick = i; goal.dist = Math.min(goal.dist, sunEdge()); });
  openSystem(i);
}

const dayView = () => hasInside ? FULL_VIEW : .5;

function visitDay(i, dist = dayView()) {
  wake();
  dropAim();
  if (visiting() && camera.dist < .5 && enough()) return travelTo(i);
  Object.assign(following, {kind: 'sun', id: 0});
  enter(i);
  fly(() => { goal.dist = dist; });
}

// From inside one day straight to another: out of its sun, across to the next star, and in again.
function travelTo(i) {
  wake();
  dropAim();
  closeFinder();
  if (i === pick) return;
  if (i < first || i > last) { choose(PERIODS[0]); back = framed; }
  const here = pick;
  retarget(() => {});
  const lagged = [...lag];
  pick = focused = i;
  setOff(here, i);
  // The view keeps its place beside the star, which is now another one.
  aim().forEach((v, j) => { lag[j] = lagged[j]; camera.target[j] = v + lagged[j]; });
}

// Back out to the stars, with a view turned far round inside a day brought back within its range.
function leaving() {
  goal.yaw = clamp(goal.yaw, HOME.yaw - SWING, HOME.yaw + SWING);
  goal.pitch = clamp(goal.pitch, HOME.pitch - TILT, HOME.pitch + TILT);
}

// Back to where we were before the day.
function leaveDay() {
  wake();
  dropAim();
  leaving();
  const to = back || frame(period);
  fly(() => Object.assign(goal, {dist: Math.max(to.dist, sunEdge() * 1.6), target: [...to.target]}));
}

// One level out: from a sector or a company to the whole day, and from the day to the stars.
function stepBack() {
  wake();
  dropAim();
  if (goal.dist < FULL_VIEW * .9) goal.dist = FULL_VIEW;
  else leaveDay();
}

// Up to one thing inside the day.
const NEAR = {sun: .075, sector: .038, inflation: .085, growth: .085, company: .02};
function goTo(thing) {
  if (!NEAR[thing.kind]) return;
  wake();
  follow(thing);
  drawn = {x: pointer.x, y: pointer.y};
  settle(thing);
  goal.dist = NEAR[thing.kind];
}

// One day back or forward, staying as deep as we are.
function stepDay(by) {
  if (!visiting()) return visitDay(pick >= 0 ? pick : last);
  const i = clamp(pick + by, 0, N - 1);
  if (i !== pick) visitDay(i, goal.dist);
}

// A scroll opens only the star that was ringed when it began. While approaching, that star holds its
// place on screen and the others fade. It opens once it is seen standing out, close up. Moving the
// pointer lets it go.
const CLOSEST = .6;                 // as near as one gets without a star
const INTENT = .4;                  // how much scrolling on a star it takes, even when already close
let aimed = null;                   // {day, x, y, rx, ry, travel, hold, from}: the star a scroll is locked on
let quiet = 9;                      // seconds since the last scroll
let arriving = false;               // the push of the wheel that opened a day is still going on
let halfway = false;                // a scroll has opened a day, and has not yet reached the whole of it

function dropAim() {
  if (aimed && aimed.hold) retarget(() => {});
  aimed = null;
}

// A hand on a turning wheel is less steady than a resting one. At rest, movement counts from
// where the pointer was at the last tick of the wheel, so an earlier shake is not held against it.
const strayed = (x, y, reach) => Math.hypot(pointer.x - x, pointer.y - y) > reach;

function checkAim() {
  if (aimed && (!pointer.over || strayed(aimed.x, aimed.y, 16) || (quiet >= .4 && strayed(aimed.rx, aimed.ry, 6))
                || aimed.day < first || aimed.day > last)) dropAim();
}

function ticked() {
  if (aimed) Object.assign(aimed, {rx: pointer.x, ry: pointer.y});
}

function aimedDay() {
  checkAim();
  if (!aimed && pointer.over && hover >= 0 && starDistance(hover, pointer.x, pointer.y) <= REACH) {
    aimed = {day: hover, x: pointer.x, y: pointer.y, rx: pointer.x, ry: pointer.y, travel: 0, hold: null,
             from: {dist: goal.dist, target: [...goal.target]}};
  }
  return aimed ? aimed.day : -1;
}

// Where a star stands on screen, as shares of the camera's distance. Kept the same all the way in,
// it leaves the star exactly where it is, however fast one scrolls.
function standing(day) {
  const {right, up} = axesNow(), away = [0, 1, 2].map(j => (camera.target[j] - live[day * 3 + j]) / camera.dist);
  return [right, up].map(axis => axis.reduce((sum, v, j) => sum + v * away[j], 0));
}

function followAim() {
  if (!aimed || !aimed.hold || visiting()) return;
  const {right, up} = axesNow(), [across, over] = aimed.hold;
  for (let j = 0; j < 3; j++) {
    const at = live[aimed.day * 3 + j], off = right[j] * across + up[j] * over;
    camera.target[j] = at + off * camera.dist;
    goal.target[j] = at + off * goal.dist;
  }
  lag.fill(0); speed.lag.fill(0);
}

// The day opens on what is seen, and changes nothing about where the camera is going or how fast.
function openAimed(dt) {
  quiet += dt;
  if (arriving && (quiet > .25 || camera.dist < dayView() * 1.5)) arriving = false;
  // Left half way in, the view settles on the whole day.
  if (halfway && quiet > .5) { halfway = false; if (visiting()) goal.dist = Math.min(goal.dist, dayView()); }
  if (!aimed || !aimed.hold || visiting() || aimed.travel < INTENT) return;
  if (goal.dist > sunEdge() || camera.dist > OPENS || focused !== aimed.day || focus < .9) return;
  const {hold, from} = aimed;
  aimed.hold = null;
  // What drifts under a resting pointer was not chosen.
  drawn = {x: pointer.x, y: pointer.y};
  arriving = halfway = true;
  Object.assign(following, {kind: 'sun', id: 0});
  enter(aimed.day, from);
  lag.fill(0); speed.lag.fill(0);
  hold.forEach((v, k) => { aside[k] = v; });
}

// The place in the sky that going closer should keep under the pointer.
function underPointer() {
  if (!pointer.over) return camera.target;
  const near = nearestStar(pointer.x, pointer.y, first, last, 80);
  if (near >= 0) return [live[near * 3], live[near * 3 + 1], live[near * 3 + 2]];
  const across = (pointer.x / innerWidth * 2 - 1) * camera.dist / viewScale[0];
  const up = (1 - pointer.y / innerHeight * 2) * camera.dist / viewScale[1];
  const cy = Math.cos(lookYaw()), sy = Math.sin(lookYaw()), cp = Math.cos(lookPitch()), sp = Math.sin(lookPitch());
  return [camera.target[0] + across * cy + up * sp * sy, camera.target[1] + up * cp,
          camera.target[2] + across * sy - up * sp * cy];
}

// Scrolling inside a day goes to whatever was pointed at when it began, and to the sun otherwise.
// It keeps to that until the pointer is moved, so going out and in again returns to the same thing.
let drawn = null;                   // where the pointer was when the scroll chose
function chooseBody() {
  if (drawn && !strayed(drawn.x, drawn.y, quiet < .4 ? 16 : 6)) return;
  drawn = {x: pointer.x, y: pointer.y};
  if (pointer.over && NEAR[pointed.kind]) follow(pointed);
  else if (closeness() < .001) follow(null);
}

const NEAREST = {sun: .055, sector: .014, inflation: .05, growth: .05, company: .014};

// One continuous movement from the farthest view to a single company and back.
function zoom(factor) {
  wake();
  checkAim();
  if (visiting() && factor < 1 && !arriving) chooseBody();
  quiet = 0;
  ticked();
  const before = goal.dist, limit = farthest(), edge = sunEdge();
  if (visiting()) {
    // The push of the wheel that opened a day stops at the whole of it. Going on goes further.
    const nearest = !hasInside ? .3 : arriving ? Math.min(before, dayView()) : NEAREST[following.kind];
    const next = clamp(before * factor, nearest, limit);
    if (factor > 1) halfway = false;
    if (next > edge) {
      const around = starAt(pick);
      leaving();
      retarget(() => { goal.target = around; goal.dist = next; });
    } else goal.dist = next;
    return;
  }
  if (factor > 1) {
    if (aimed && aimed.hold) { aimed.hold = null; retarget(() => {}); }
    if (pick < 0) measureFrom(framed.target);
    const before = Math.min(goal.dist, limit);
    const next = clamp(before * factor, .25, limit);
    // Backing away returns to the middle of the view, and still remembers the star.
    const home = limit > before ? (next - before) / (limit - before) : 1;
    if (aimed) aimed.travel = 0;
    if (next >= limit) aimed = null;
    goal.dist = next;
    return retarget(() => { goal.target = goal.target.map((v, j) => mix(v, framed.target[j], home)); });
  }
  const day = building || unfolded < 1 ? -1 : aimedDay();
  ticked();
  if (pick >= 0) {
    // Turning back while its sun is still in view returns to that day.
    if (camera.dist <= edge && (day < 0 || day === pick)) {
      return retarget(() => { goal.dist = edge; });
    }
    pick = -1;
  }
  if (day >= 0) {
    if (!aimed.hold) {
      measureFrom(starAt(day));
      aimed.hold = standing(day);
    }
    aimed.travel -= Math.log(factor);
    // Up to the star, and once that is clearly meant, on to the whole of its day.
    goal.dist = Math.max(goal.dist * factor, Math.min(goal.dist, aimed.travel < INTENT ? edge : dayView()));
    return;
  }
  const next = clamp(before * factor, Math.min(before, CLOSEST), limit);
  const anchor = underPointer().slice(), pull = 1 - next / before;
  goal.dist = next;
  retarget(() => { goal.target = goal.target.map((v, j) => mix(v, anchor[j], pull)); });
}

function turn(across, down) {
  const inside = visiting();
  goal.yaw = lean(goal.yaw, across, HOME.yaw, inside ? ROUND : SWING);
  goal.pitch = lean(goal.pitch, down, HOME.pitch + (inside ? OVER - TILT : 0), inside ? OVER : TILT);
}

// ---- pointing ----

// What the pointer is on inside a day. It tests the same positions that are drawn.
function nearestBody(x, y) {
  let best = null, least = 1;
  const consider = (kind, id, spot, radius) => {
    if (!spot) return;
    // What is pointed at stays so until another is clearly nearer, and more so while the pointer rests.
    const held = pointed.kind === kind && pointed.id === id;
    const score = Math.hypot(spot.x - x, spot.y - y) / (radius * (held ? pointer.moved ? 1.4 : 2.2 : 1));
    if (score < least) { least = score; best = {kind, id}; }
  };
  const see = (thing, radius, spare) => {
    const s = projectInside(thing.x, thing.y, thing.z);
    if (s) consider(thing.kind, thing.id, s, pixelsAt(radius, s.w) + spare);
  };
  planets.forEach((p, id) => see({...p, kind: 'sector', id}, PLANET, 12));
  worlds.forEach(w => { if (w.shown) see({...w, id: 0}, WORLD, 14); });
  if (best) return best;
  see({kind: 'sun', id: 0, x: 0, y: sunHeight(), z: 0}, SUN, 4);
  if (best) return best;
  for (const c of crowd.slots) see({kind: 'company', id: c.id, x: c.x, y: c.y, z: c.z}, BODY, 9);
  // A ring wins over the dust behind it, unless the pointer is right on a company.
  if (best && least < .4) return best;
  const line = ringAt(x, y);
  return line || best;
}

function ringAt(x, y) {
  let best = null, least = 18;
  for (const [ring, kind] of [[0, 'rupee'], [1, 'rate']]) {
    if (!system.day_.known[ring]) continue;
    let last = null;
    for (let k = 0; k < YEAR; k += 3) {
      const spot = projectInside(...onRing(ring, k));
      if (spot && last && spot.w > .8 && last.w > .8) {
        const dx = spot.x - last.x, dy = spot.y - last.y, long = dx * dx + dy * dy || 1;
        const t = clamp(((x - last.x) * dx + (y - last.y) * dy) / long, 0, 1);
        const half = clamp(pixelsAt(RING_WIDTH[ring], spot.w), ...SLIM);
        const gap = Math.hypot(last.x + dx * t - x, last.y + dy * t - y) - half - (pointed.kind === kind ? 8 : 0);
        if (gap < least) { least = gap; best = {kind, id: 0}; }
      }
      last = spot;
    }
  }
  return best;
}

// Something is being looked at, so nothing on screen may slip away.
const attended = () => hover >= 0 || pointed.kind !== null || onWords || finderOpen() || $('guide').classList.contains('open')
  || document.querySelector(':focus-visible') !== null;

// What was pointed at or clicked keeps its words until the pointer is really moved. Things drift under
// a resting pointer all the time, and none of them was chosen.
const settled = {x: -99, y: -99};
function settle(thing) {
  Object.assign(pointed, thing ? {kind: thing.kind, id: thing.id} : {kind: null, id: -1});
  Object.assign(settled, {x: pointer.x, y: pointer.y});
}

// On the way somewhere, the stars that pass under the pointer are not named.
const flying = () => visiting() || pan !== null && Math.abs(Math.log(camera.dist / goal.dist)) > .04;

function updateHover() {
  const free = pointer.over && !touches.size && !trip.on, inside = insideness() > .5;
  if (!free || !inside) settle(null);
  else if (pointer.moved && strayed(settled.x, settled.y, 2)) settle(nearestBody(pointer.x, pointer.y));
  checkAim();
  hover = !free || inside || building || unfolded < 1 ? -1
    : aimed ? aimed.day : flying() ? -1 : holdStar(hover, pointer.x, pointer.y, !pointer.moved, first, last);
  pointer.moved = false;
  canvas.style.cursor = idle > 6 && visiting() && !attended() ? 'none' : hover >= 0 || NEAR[pointed.kind] ? 'pointer' : 'grab';
}

// ---- input ----

canvas.onpointerdown = event => {
  wake();
  // A click beside the calendar only puts it away.
  swallow = finderOpen();
  dropAim();
  closeFinder();
  canvas.setPointerCapture(event.pointerId);
  pressed = hover >= 0 && starDistance(hover, event.clientX, event.clientY) <= LET_GO ? hover
    : visiting() ? -1
    : nearestStar(event.clientX, event.clientY, first, Math.min(last, head), event.pointerType === 'mouse' ? REACH : 24);
  touches.set(event.pointerId, [event.clientX, event.clientY]);
  dragged = touches.size > 1 ? 99 : 0;
  pinch = 0;
};
canvas.onpointermove = event => {
  if (event.clientX !== pointer.x || event.clientY !== pointer.y) wake();
  Object.assign(pointer, {x: event.clientX, y: event.clientY, over: event.pointerType === 'mouse', moved: true});
  if (!touches.has(event.pointerId)) return;
  const [x, y] = touches.get(event.pointerId);
  touches.set(event.pointerId, [event.clientX, event.clientY]);
  if (touches.size === 2) {
    const [a, b] = [...touches.values()], gap = Math.hypot(a[0] - b[0], a[1] - b[1]);
    if (pinch) zoom(pinch / gap);
    pinch = gap;
    return;
  }
  dragged += Math.abs(event.clientX - x) + Math.abs(event.clientY - y);
  if (dragged <= 5) return;
  turn((event.clientX - x) * .0035, (event.clientY - y) * .0028);
};
addEventListener('pointermove', event => {
  const words = event.pointerType === 'mouse' && event.target.closest && event.target.closest('.words, #marks, #finder, #guide');
  onWords = !!words;
  if (words) wake();
}, {passive: true});
document.documentElement.addEventListener('pointerleave', () => { onWords = false; });
const release = event => { touches.delete(event.pointerId); pinch = 0; };
canvas.onpointercancel = release;
canvas.onpointerleave = () => { pointer.over = false; };
canvas.onpointerup = event => {
  release(event);
  if (dragged > 5 || touches.size || swallow) return;
  if (pressed >= 0) return visitDay(pressed);
  if (insideness() < .5) return;
  // A click goes up to a thing. On empty space, it goes back to the whole day.
  const thing = nearestBody(event.clientX, event.clientY);
  if (thing && NEAR[thing.kind]) goTo(thing);
  else if (goal.dist < FULL_VIEW * .9) stepBack();
};
const scrolled = event => {
  event.preventDefault();
  zoom(Math.exp(event.deltaY * (event.deltaMode ? .04 : .0012)));
};
canvas.addEventListener('wheel', scrolled, {passive: false});
$('marks').addEventListener('wheel', scrolled, {passive: false});

// Only the moments people look for. Home shows all of time, and the line of years leads to the rest.
for (const period of PERIODS.filter(p => p !== PERIODS[0] && !p.name.includes('–'))) {
  const button = document.createElement('button');
  button.textContent = period.name;
  button.onclick = () => visit(period);
  $('periods').append(button);
}
$('home').onclick = goHome;
$('back').onclick = () => { closeFinder(); stepBack(); };
$('previous').onclick = () => stepDay(-1);
$('next').onclick = () => stepDay(1);
// The same word at both depths: play this again, the stars day by day or this one day. Pressed
// while it plays, it stops.
$('replay').onclick = () => {
  if (visiting()) { closeFinder(); wake(); return replayDay(); }
  const stop = building;
  closeGuide();                     // it would cover the date that runs along
  goHome();
  if (!stop) { head = 0; building = true; }
};
$('ramp').style.background = `linear-gradient(90deg, ${STOPS.map((stop, i) => `${cssColour(stop)} ${STOP_AT[i] * 100}%`)})`;
