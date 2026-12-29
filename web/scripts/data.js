'use strict';

// One row per trading day: [date, log volatility, log depth below peak, log return].
// `systems` is what lies inside the days, as packed by day_systems.py. It is read in inside.js.
const {days: DAYS, systems: SYSTEMS} = JSON.parse(document.getElementById('data').textContent);
const N = DAYS.length;

const clamp = (x, low, high) => Math.min(high, Math.max(low, x));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const ease = t => t * t * (3 - 2 * t);
const hash = i => { const x = Math.sin(i * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };

const heatOf = logVolatility => clamp((logVolatility + 5.4) / 2.5, 0, 1);
const HEAT = Float32Array.from(DAYS, day => heatOf(day[1]));
const indexOn = date => { const i = DAYS.findIndex(day => day[0] >= date); return i < 0 ? N : i; };

// One short way to write a date, "18 Sep 2013", and one long.
const formatDate = date => longDate(date).replace(/[A-Z][a-z]+/, month => month.slice(0, 3));
const longDate = date => new Date(date + 'T00:00:00Z').toLocaleDateString('en-GB',
  {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
const percent = (value, digits = 1) => `${value > 0 ? '+' : value < 0 ? '−' : ''}${Math.abs(value).toFixed(digits)}%`;

const facts = day => ({
  move: 100 * Math.expm1(day[3]),
  belowPeak: -100 * Math.expm1(day[2]),
});
