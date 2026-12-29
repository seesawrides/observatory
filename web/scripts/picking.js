'use strict';

const REACH = 14;           // pixels around the pointer in which a star can be picked
const LET_GO = 20;          // a held star is released beyond this

const starOnScreen = i => project(live[i * 3], live[i * 3 + 1], live[i * 3 + 2]);

function starDistance(i, x, y) {
  const spot = i >= 0 ? starOnScreen(i) : null;
  return spot ? Math.hypot(spot.x - x, spot.y - y) : Infinity;
}

function nearestStar(x, y, first, last, reach = REACH) {
  let best = -1, least = reach;
  for (let i = first; i <= last; i++) {
    const distance = starDistance(i, x, y);
    if (distance < least) { least = distance; best = i; }
  }
  return best;
}

// Keep the held star until another is clearly nearer. While the pointer rests, stars drifting
// past need a larger lead, so the choice does not flicker.
function holdStar(held, x, y, resting, first, last) {
  const best = nearestStar(x, y, first, last);
  if (held < first || held > last) return best;
  const now = starDistance(held, x, y);
  if (now > LET_GO) return best;
  if (best < 0 || best === held) return held;
  return starDistance(best, x, y) < now - (resting ? 5 : 1) ? best : held;
}

// The star under the pointer slows almost to rest, and picks up again when the pointer leaves.
// It edits `live`, so what is drawn and what is picked stay the same.
const SLOWED = .92;
const held = new Map();

function holdStill(dt) {
  if (hover >= 0 && !held.has(hover)) held.set(hover, {at: [0, 1, 2].map(k => live[hover * 3 + k]), weight: 0});
  for (const [i, grip] of held) {
    grip.weight = mix(grip.weight, i === hover ? SLOWED : 0, 1 - Math.exp(-dt * (i === hover ? 7 : 2)));
    if (i !== hover && grip.weight < .005) { held.delete(i); continue; }
    for (let k = 0; k < 3; k++) live[i * 3 + k] = mix(live[i * 3 + k], grip.at[k], grip.weight);
  }
}
