'use strict';

const UNFOLD = 2, BUILD = 55, IDLE = 60;
let frozen = false;               // tests stop the clock with this

function step(dt) {
  if (!calm) time += dt;
  phase += dt * 1.5;
  idle += dt;
  unfolded = Math.min(1, unfolded + dt / UNFOLD);
  if (building) {
    head = Math.min(N - 1, head + dt * N / BUILD);
    if (head >= N - 1) building = false;
  } else head = N - 1;
  if (idle > IDLE && !drifting && !building && !attended() && pick < 0 && first === 0 && last === N - 1) {
    drifting = true;
    dropAim();
    retarget(() => Object.assign(goal, frame(PERIODS[0])));
  }
  moveStars(time, unfolded);
  holdStill(dt);
  // Before the camera, so that it follows things where they are now.
  moveSystem(dt);
  moveCamera(dt, drifting ? .9 : calm ? 14 : 6);
  followAim();
  openDay(dt);
  openAimed(dt);
  // A day is let go only once the camera has pulled clear of its sun, so it never blinks out.
  if (pick >= 0 && !visiting() && camera.dist > sunEdge() && !sun) pick = -1;
  fitCanvas();
  updateView(innerWidth, innerHeight);
  updateHover();
  updateLabels();
}

const meter = {frames: [], work: 0, slow: 0, beat: 1000 / 60};   // beat: the screen's own, once seen
function measure(gap, work) {
  meter.frames.push(gap);
  meter.work = mix(meter.work, work, .05);
  if (meter.frames.length < 90) return;
  const sorted = meter.frames.sort((a, b) => a - b), mean = sorted.reduce((a, b) => a + b) / sorted.length;
  meter.frames = [];
  // If the gas is too much for this machine, draw it smaller. The stars stay sharp.
  meter.beat = clamp(sorted[9], 11, meter.beat);
  // A few late frames are a hiccup. One in ten, for two counts running, is too much work.
  meter.slow = sorted[80] > meter.beat * 1.4 ? meter.slow + 1 : 0;
  if (meter.slow >= 2 && softStep < SOFT_SCALES.length - 1) { softStep++; meter.slow = 0; }
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  setText($('meter'), `${(1000 / mean).toFixed(0)} frames a second\nslowest 5%: ${sorted[85].toFixed(1)} ms\n` +
    `script: ${meter.work.toFixed(1)} ms\n` +
    `gas drawn at ${SOFT_SCALES[softStep] * 100}%\n${canvas.width} × ${canvas.height}\n` +
    gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
}

choose(PERIODS[0]);
let before = 0;
function loop(now) {
  requestAnimationFrame(loop);
  if (frozen) return;
  const started = performance.now(), gap = now - before;
  if (before) {
    step(Math.min(.05, gap / 1000));
    draw();
    if (gap < 250) measure(gap, performance.now() - started);
  }
  before = now;
}
requestAnimationFrame(loop);
