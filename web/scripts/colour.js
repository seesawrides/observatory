'use strict';

// Colour means how violent, never up or down. As with real stars, calm is red-amber and the most
// violent blue-white.
const STOPS = [[.86, .34, .20], [1, .60, .28], [1, .86, .60], [.93, .94, 1], [.55, .70, 1]];
const STOP_AT = [0, .28, .5, .72, 1];
const cssColour = rgb => `rgb(${rgb.map(v => Math.round(v * 255))})`;

// The same ramp the shaders use, for things drawn as page elements.
function colourOf(heat) {
  const k = Math.max(1, STOP_AT.findIndex(at => heat <= at));
  const t = clamp((heat - STOP_AT[k - 1]) / (STOP_AT[k] - STOP_AT[k - 1]), 0, 1);
  return cssColour(STOPS[k].map((v, j) => mix(STOPS[k - 1][j], v, t)));
}
