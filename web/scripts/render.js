'use strict';

const SOFT_SCALES = [.5, .4, .32, .25];
let softStep = 1;
let density = 1;

let sun = 0;                        // how much of the picked day is showing in place of its star
let focus = 0, focused = -1;        // how far the other stars have faded, and around which one
const deepness = () => pick >= 0 ? sun : 0;
// How far one has come into the day: 0 at its sun, 1 with the whole system in view.
const insideness = () => pick >= 0 && enough() ? smooth(.5, .32, camera.dist) : 0;

// The day follows how close we are, but never faster than a third of a second from none to whole.
function openDay(dt) {
  const wanted = pick >= 0 ? ease(nearing(OPENS, .5)) : 0;
  sun += clamp(wanted - sun, -3 * dt, 3 * dt);
  const target = aimed ? aimed.day : pick;
  if (target >= 0) focused = target;
  const near = target >= 0 ? smooth(2.2, OPENS, camera.dist) : 0;
  focus += clamp(near - focus, -4 * dt, 4 * dt);
  system.open = deepness();
  // What lies around the sun is there all along, a little drawn in, and comes to light as one nears
  // it. If it also grew, the way in would seem to speed up.
  system.lit = ease(nearing(.9, .36)) * system.open * trip.fold;
  system.grow = mix(.9, 1, nearing(OPENS, FULL_VIEW)) * trip.fold;
}

function fitCanvas() {
  density = Math.min(devicePixelRatio || 1, 2);
  const width = Math.max(2, Math.round(innerWidth * density)), height = Math.max(2, Math.round(innerHeight * density));
  if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, {width, height});
  const part = share => [Math.ceil(width * share), Math.ceil(height * share)];
  target('soft', ...part(SOFT_SCALES[softStep]));
  if (pick < 0) return;
  target('scene', width, height, true);
  for (const name of ['nearA', 'nearB']) target(name, ...part(.25));
  for (const name of ['wideA', 'wideB']) target(name, ...part(.0625));
}

function draw() {
  const deep = deepness(), period = first > 0 || last < N - 1;
  const stars = {view, head: head >= N - 1 ? 1e6 : head, first, last, phase, density, unfolded: smooth(0, .7, unfolded),
                 chosen: focused, focus, sunk: deep, middle: focused >= 0 ? starAt(focused).map((v, j) => v + trip.glide[j]) : [0, 0, 0]};
  refill(liveBuffer, live);

  onto('soft');
  gl.disable(gl.DEPTH_TEST);
  gl.disable(gl.BLEND);
  cover('sky', {aspect: innerWidth / innerHeight, yaw: lookYaw(), pitch: lookPitch()});
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
  drawGas(deep, period);
  gl.bindVertexArray(starLayout);
  use('star', {...stars, dim: 1, halo: 1, density: density * SOFT_SCALES[softStep]});
  gl.drawArrays(gl.POINTS, 0, N);
  if (deep > 0) drawGlow(deep);

  // The galaxy goes straight to the screen. A day is drawn apart, in full range of light, and bloomed.
  onto(deep > 0 ? 'scene' : null);
  gl.disable(gl.BLEND);
  cover('copy', {from: targets.soft.texture});
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
  gl.bindVertexArray(dustLayout);
  use('dust', {view, time, density});
  gl.drawArrays(gl.POINTS, 0, DUST);
  gl.bindVertexArray(starLayout);
  use('thread', {...stars, dim: (period ? .022 : .05) * stars.unfolded});
  gl.drawArrays(gl.LINE_STRIP, 0, Math.min(N, Math.floor(head) + 1));
  use('star', {...stars, dim: 1, halo: 0});
  gl.drawArrays(gl.POINTS, 0, N);
  if (deep > 0) { drawSystem(deep); bloom(deep); }
}

function drawGas(deep, period) {
  const facing = Math.abs(Math.cos(camera.yaw) * Math.cos(camera.pitch));
  const flat = smooth(.15, .7, facing), fade = (1 - .9 * deep) * (1 - .6 * focus) * unfolded;
  gl.bindVertexArray(NOTHING);
  // A sheet is flat, so it thins out as the eye comes up to it. Flown through, its edge would cut the sky.
  const eye = camera.target[2] + trip.glide[2] + camera.dist * axes.back[2];
  sheets.forEach((sheet, era) => {
    const length = N / ERAS, born = clamp((head - sheet.first) / length, 0, 1);
    const share = period ? .3 * clamp((Math.min(last, sheet.first + length) - Math.max(first, sheet.first)) / length, 0, 1) : 1;
    const light = .3 * born * share * fade * flat * (1 + .1 * Math.sin(phase * .6 + era))
      * smooth(.1, 1.4, camera.dist) * smooth(.15, 1.1, eye - sheet.depth);
    if (light < .002) return;
    use('sheet', {view, bounds: BOUNDS, depth: sheet.depth, gas: sheet.gas, time, light, seed: sheet.seed});
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  });
  if (head < N - 1) return;
  const radius = period ? .24 : .3, light = (period ? .17 : mix(.075, .045, flat)) * fade;
  if (light < .004) return;
  movePuffs();
  gl.bindVertexArray(puffs.layout);
  use('puff', {view, size: [radius * viewScale[0], radius * viewScale[1]], radius, grain: 3.4, light, nearest: .12, time});
  gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, puffs.days.length);
}

// ---- inside a day ----

const clip = (x, y, z) => [0, 1, 2, 3].map(j => systemView[j] * x + systemView[4 + j] * y + systemView[8 + j] * z + systemView[12 + j]);
const sized = r => [r * viewScale[0], r * viewScale[1]];
const sunNow = () => ({at: clip(0, enough() ? sunHeight() : 0, 0), heat: enough() ? system.now.heat : HEAT[pick],
                       fear: enough() ? system.now.fear : 15, seed: hash((enough() ? system.day : pick) + .3), light: 1});
// On the way from one day to the next there are two suns: the one left behind and the one ahead.
function suns() {
  if (!trip.other) return [sunNow()];
  const {day, heat, fear} = trip.other, side = trip.swapped ? -1 : 1;
  const light = trip.swapped ? 1 - smooth(.72, .98, trip.u) : smooth(.04, .3, trip.u);
  return [sunNow(), {at: clip(...trip.way.map(v => v * side)), heat, fear, seed: hash(day + .3), light}];
}

function drawGlow(deep) {
  gl.blendFunc(gl.ONE, gl.ONE);
  for (const {at, heat, fear, seed, light} of suns()) {
    if (at[3] < .06) continue;
    const breath = 1 + .05 * Math.sin(time * .9 + seed * 9) + .03 * Math.sin(time * 2.3);
    cover('corona', {centre: [at[0] / at[3], at[1] / at[3]], size: sized(SUN / at[3]), extent: 13, time, heat, seed,
                     fear: fear * breath, light: deep * light});
  }
  const light = .03 * system.lit;
  if (!enough() || light < .001) return;
  const radius = .62;
  gl.bindVertexArray(cloudLayout);
  use('gas', {view: systemView, size: sized(radius), radius, light, time});
  gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, Math.ceil(crowd.slots.length / EVERY));
}

function drawSystem(deep) {
  const screen = [canvas.width, canvas.height], centre = sunNow(), inside = enough() && system.lit > .002;
  const wide = (radius, w) => pixelsAt(radius, w) * density;
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LEQUAL);
  gl.depthMask(true);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE);
  const bodies = suns().map(star => ({star, at: star.at}));
  if (inside) planets.forEach((p, i) => bodies.push({p, seed: hash(i + 40), radius: PLANET, at: clip(p.x, p.y, p.z)}));
  if (inside) worlds.forEach((p, i) => { if (p.shown) bodies.push({p, seed: .17 + .5 * i, radius: WORLD, at: clip(p.x, p.y, p.z)}); });
  bodies.sort((a, b) => b.at[3] - a.at[3]);
  for (const {star, p, seed, radius, at} of bodies) {
    if (at[3] < .06) continue;
    if (star) {
      cover('sun', {centre: at, size: sized(SUN), time, heat: star.heat, seed: star.seed, light: deep * star.light,
                    wide: wide(SUN, at[3])});
      continue;
    }
    const to = [-p.x, sunHeight() - p.y, -p.z], long = Math.hypot(...to) || 1, size = radius * system.grow * (1 + .1 * p.lift);
    const toward = [axes.right, axes.up, axes.back].map(axis => (axis[0] * to[0] + axis[1] * to[1] + axis[2] * to[2]) / long);
    cover('planet', {centre: at, size: sized(size), toward, heat: p.heat, seed, spin: time * .06 + seed * 9, time,
                     wide: wide(size, at[3]), lift: p.lift, light: smooth(0, .5, system.lit)});
  }
  gl.depthMask(false);
  gl.blendFunc(gl.ONE, gl.ONE);
  if (inside) {
    const chosen = pointed.kind === 'company' ? crowd.slots.findIndex(c => c.id === pointed.id) : -1;
    gl.bindVertexArray(moteLayout);
    use('arc', {view: systemView, screen, sweep: .75, light: .2, chosen});
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 24, crowd.slots.length);
    use('mote', {view: systemView, screen, density, time, chosen, sun: centre.at, light: 1,
                 body: BODY * viewScale[1] * canvas.height});
    gl.drawArraysInstanced(gl.POINTS, 0, 1, crowd.slots.length);
    gl.bindVertexArray(strandLayout);
    use('strand', {view: systemView, screen, light: system.lit});
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, strands.length / 6 - 3);
    rings.forEach((ring, k) => {
      if (!system.day_.known[k]) return;
      gl.bindVertexArray(ringLayouts[k]);
      use('ring', {view: systemView, screen, slim: SLIM.map(v => v * density), turn: ring.turn, radius: RINGS[k],
                   width: RING_WIDTH[k], time, grow: system.grow,
                   silk: k ? 0 : 1, light: system.lit, lift: ring.lift});
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, YEAR * 2);
    });
  }
  const haste = Math.hypot(...trip.rush);
  if (haste > .5) {                 // what one passes on the way, and nothing else
    gl.bindVertexArray(passingLayout);
    use('passing', {view: systemView, centre: trip.at, moved: trip.moved, dash: trip.rush.map(v => v * .035),
                    light: deep * smooth(.5, 9, haste)});
    gl.drawArrays(gl.LINES, 0, PASSING * 2);
  }
  gl.disable(gl.DEPTH_TEST);
}

function bloom(strength) {
  gl.disable(gl.BLEND);
  const texel = (name, x, y) => [x / targets[name].width, y / targets[name].height];
  const pass = (to, name, from, extra) => { onto(to); cover(name, {from: targets[from].texture, ...extra}); };
  pass('nearA', 'shrink', 'scene', {texel: texel('scene', 1, 1), least: .16});
  pass('wideA', 'shrink', 'nearA', {texel: texel('nearA', 1, 1), least: 0});
  for (const [size, times] of [['near', 1], ['wide', 3]]) for (let k = 0; k < times; k++) {
    pass(size + 'B', 'blur', size + 'A', {texel: texel(size + 'A', 1, 0)});
    pass(size + 'A', 'blur', size + 'B', {texel: texel(size + 'B', 0, 1)});
  }
  onto(null);
  cover('finish', {from: targets.scene.texture, near: targets.nearA.texture, wide: targets.wideA.texture, strength});
}
