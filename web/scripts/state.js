'use strict';

const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

// What the page is showing right now. Every other file reads these.
let pick = -1;                    // the day being visited, or -1
let hover = -1;                   // the star under the pointer, or -1
let first = 0, last = N - 1;      // the chosen period
let head = N - 1;                 // newest day shown; moves only during "watch it build"
let building = false;
let visited = false;              // has any day been opened yet
let drifting = false;             // slow return home after a long rest
let unfolded = calm ? 1 : 0;
let idle = 0, time = 0, phase = 0;

const pointed = {kind: null, id: -1};    // what the pointer is on inside a day
