'use strict';

// ---- labels that follow the sky ----

const MARKS = [['2020-03-23', 'March 2020']].filter(([date]) => date >= DAYS[0][0] && indexOn(date) < N).map(([date, text]) => {
  const label = document.createElement('span');
  label.textContent = text;
  $('marks').append(label);
  return {day: indexOn(date), label};
});

// Time runs front to back, so each year gets a faint label at its own depth, below the stars.
// From all of time, clicking one opens its five years. Among those, it goes to the year itself.
const blockOf = year => PERIODS.filter(p => p.name.includes('–') && Number(p.name.slice(0, 4)) <= year).pop();
const YEARS = [...new Set(DAYS.map(day => day[0].slice(0, 4)))].map(text => {
  const year = Number(text), label = document.createElement('button');
  label.className = 'year';
  label.textContent = text;
  label.onclick = () => visit(period === PERIODS[0] && blockOf(year) ? blockOf(year) : yearPeriod(year));
  $('marks').append(label);
  return {year, day: indexOn(text), label};
});

// Beside a block's years, the way to the blocks before and after it.
const BLOCKS = PERIODS.filter(p => p.name.includes('–'));
const STEPS = [-1, 1].map(way => {
  const button = document.createElement('button');
  button.className = 'block';
  button.onclick = () => visit(button.period);
  $('marks').append(button);
  return {way, button};
});

// The row of years stands above the words below it, closer together where there is little room.
const yearGap = years => Math.min(68, innerWidth / (years + 3.3));
const rowHeight = () => innerHeight - (innerWidth <= 900 ? 142 : 92);

function placeSteps(block, years, fade) {
  for (const {way, button} of STEPS) {
    const next = block && BLOCKS[BLOCKS.indexOf(block) + way];
    const light = next ? .8 * fade : 0;
    button.style.opacity = light;
    button.style.pointerEvents = light > .3 ? 'auto' : 'none';
    button.tabIndex = light > .3 ? 0 : -1;
    if (!next) continue;
    button.period = next;
    setText(button, way < 0 ? `‹ ${next.name}` : `${next.name} ›`);
    const x = innerWidth / 2 + way * ((years - 1) / 2 * yearGap(years) + 1.3 * yearGap(years));
    button.style.transform = `translate(calc(${x}px - 50%), ${rowHeight() - 9}px)`;
  }
}

// From all of time the years sit on a line in space, low and left of the stars, running back to
// front. Closer in there is room for every year, so they stand in an even row.
function placeYears(fade) {
  // Inside a single year, the row still shows its neighbours.
  const single = /^\d{4}$/.test(period.name) && blockOf(Number(period.name));
  const begin = single ? single.first : first, end = single ? single.last : last;
  const long = end - begin > 8 * 252, placed = [], size = framed.dist / HOME.dist;
  const x = framed.target[0] - .55 * size, y = framed.target[1] - .46 * size;
  const inRow = long || single || period === PERIODS[0] || BLOCKS.includes(period)
    ? YEARS.filter(({day}) => day >= begin && day <= end) : [];
  // A period can begin partway through the year before the first label, as the record itself does.
  const startYear = Number(DAYS[begin][0].slice(0, 4));
  const at = day => {
    if (long) return project(x, y, rest[day * 3 + 2]);
    const k = inRow.findIndex(entry => entry.day === day);
    return k < 0 ? null : {x: innerWidth / 2 + (k - (inRow.length - 1) / 2) * yearGap(inRow.length), y: rowHeight()};
  };
  // The block on show, or the one holding the year on show.
  placeSteps(single || (BLOCKS.includes(period) ? period : null), inRow.length, fade);
  // Newest first, so that where labels would collide the recent year wins.
  for (let k = YEARS.length - 1; k >= 0; k--) {
    const {year, day, label} = YEARS[k];
    const spot = at(day);
    const wanted = spot && inRow.length && day >= begin && day <= Math.min(end, head) && year >= startYear
      && (!long || year % 5 === 0 || year === startYear);
    label.classList.toggle('on', period.name === String(year));
    const room = wanted && spot.y < innerHeight - 60 && placed.every(p => Math.hypot(p.x - spot.x, (p.y - spot.y) * 3) > 30);
    const light = room ? .8 * fade : 0;
    label.style.opacity = light;
    label.style.pointerEvents = light > .3 ? 'auto' : 'none';
    label.tabIndex = light > .3 ? 0 : -1;
    // Labels keep moving while they fade.
    if (spot) label.style.transform = `translate(calc(${spot.x}px - 50%), ${spot.y - 9}px)`;
    if (room) placed.push(spot);
  }
  // A hair of light joins them, so they read as one direction: time. In a row, the labels are enough.
  const from = long ? at(begin) : null, to = long ? at(Math.min(end, Math.floor(head))) : null;
  $('rail').style.opacity = long && placed.length > 1 ? fade : 0;
  if (!from || !to) return;
  // The nearest end can fall below the window; stop the line above the buttons.
  const low = innerHeight - 70;
  const kept = to.y > low && to.y > from.y ? clamp((low - from.y) / (to.y - from.y), 0, 1) : 1;
  Object.assign($('rail').style, {width: `${Math.hypot(to.x - from.x, to.y - from.y) * kept}px`,
    transform: `translate(${from.x}px, ${from.y}px) rotate(${Math.atan2(to.y - from.y, to.x - from.x)}rad)`});
}


// ---- words that follow a thing ----

const moved = move => unmoved(move) ? 'did not move' : `${move < 0 ? 'fell' : 'rose'} ${(Math.abs(move) * 100).toFixed(1)}%`;
const ordinal = n => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'}`;

// Where a move stands among all of that day: `list` holds every one of them, as shares of one.
const unmoved = move => Math.abs(move) < .0005;
function placed(move, list, whose) {
  const above = list.filter(other => other > move).length, below = list.filter(other => other < move).length;
  const level = list.length - above - below - 1, shared = level ? `, level with ${level === 1 ? 'one other' : `${level} others`}` : '';
  if (above === below) return level === list.length - 1 ? `One of ${whose}, which all moved alike` : `In the very middle of ${whose}`;
  if (!above) return `The ${unmoved(move) ? 'best' : move > 0 ? 'biggest rise' : 'smallest fall'} of ${whose}${shared}`;
  if (!below) return `The ${unmoved(move) ? 'worst' : move < 0 ? 'biggest fall' : 'smallest rise'} of ${whose}${shared}`;
  return above < below ? `${ordinal(above + 1)} best of ${whose}` : `${ordinal(below + 1)} worst of ${whose}`;
}

// On how many of the days behind its distance from the sun a sector went the way the market did.
const WINDOW = 60;
function sameWay(sector, session) {
  let same = 0, days = 0;
  for (let s = session - WINDOW + 1; s <= session; s++) {
    const own = recorded(ROWS.move + sector, s), market = recorded(ROWS.market, s);
    if (own === null || market === null) continue;
    days++; same += own * market > 0;
  }
  return [same, days];
}

const monthOf = (month, long = 'long') => {
  const name = new Date(month + '-01T00:00:00Z').toLocaleDateString('en-GB', {month: 'long', timeZone: 'UTC'});
  return long === 'long' ? name : name.slice(0, 3);
};
function quarterOf(month, long = 'long') {
  const [y, m] = month.split('-').map(Number), until = monthOf(`${y}-${String(m + 2).padStart(2, '0')}`, long);
  return long === 'long' ? `${monthOf(month)} to ${until} ${y}` : `${monthOf(month, long)}–${until}`;
}

// What the words are about: the thing pointed at or, close up, the one that was gone to.
const subject = () => pointed.kind ? pointed
  : visiting() && enough() && !trip.on && closeness() > .6 && NEAR[following.kind] ? following : pointed;

function describe({kind, id}) {
  const day = system.day_, now = YEAR - 1;
  if (SLOW[kind]) {
    const {list, ago, held} = day.slow[kind], {from, value, published, again} = list[list.length - 1];
    const size = Math.abs(value).toFixed(1);
    const date = DAYS[day.day][0];
    const whose = kind === 'inflation' ? `Inflation for ${monthOf(from)} ${from.slice(0, 4)}` : `Growth in ${quarterOf(from)}`;
    // The dates are when a figure was due, as near as is known.
    const known = !published ? '. No rate was published for that month, so it is worked out from the price index'
      : date >= published ? held ? ', the newest figure so far' : ''
      : again ? `. Not known that day: this series came out in ${monthOf(published.slice(0, 7))} ${published.slice(0, 4)}`
      : `. Not known that day: it came out around ${longDate(published)}`;
    return [kind === 'inflation' ? `Prices ${value < 0 ? 'fell' : 'rose'} ${size}% in a year`
              : `The economy ${value < 0 ? 'shrank' : 'grew'} ${size}% in a year`,
      `${whose}${known}.${ago === null ? '' : ` A year before it was ${ago.toFixed(1).replace('-', '−')}%`}`];
  }
  // While the day is still falling in, its numbers are not there yet.
  if (!arrived() && kind !== 'rupee' && kind !== 'rate') {
    return [kind === 'sector' ? SECTORS[id] : kind === 'sun' ? 'The market' : COMPANIES[id], ''];
  }
  if (kind === 'sector') {
    const p = day.planets[id], [same, days] = sameWay(id, SESSION_OF.get(DAYS[day.day][0]));
    return [`${SECTORS[id]} ${moved(p.move)}${p.sinceTwo ? ' over two trading days' : ''}`,
            `${placed(p.move, day.planets.map(q => q.move), 'the nine sectors')}. It went the market’s way on ${
              same} of the last ${days} trading days`];
  }
  if (kind === 'sun') {
    return [`The market ${moved(day.move)}`, `India VIX, which measures fear, stood at ${
      day.fear.toFixed(0)}. It is usually near ${SYSTEMS.usualFear.toFixed(0)}`];
  }
  if (kind === 'company') {
    const k = day.crowd.who.indexOf(id);
    if (k < 0) return [COMPANIES[id], ''];
    const move = day.crowd.move[k] / 1e4, points = ((move - day.move) * 100).toFixed(1), apart = Math.abs(points);
    return [`${COMPANIES[id]} ${moved(move)}`,
            `${placed(move, Array.from(day.crowd.move, other => other / 1e4), `${day.crowd.count} companies`)}, ${
      apart ? `${apart.toFixed(1)} ${apart === 1 ? 'point' : 'points'} ${points > 0 ? 'better' : 'worse'} than the market`
        : 'and level with the market'}`];
  }
  // After the last day on record, the last value is held.
  const until = (SYSTEMS.until || {})[kind], late = until && DAYS[day.day][0] > until ? `. Last recorded on ${longDate(until)}` : '';
  if (kind === 'rupee') {
    const year = day.rupee[0] / day.rupee[now] - 1;
    return [`The rupee, ${day.rupee[now].toFixed(2)} to the dollar`,
            `A year before it was ${day.rupee[0].toFixed(2)}, so it ${
              Math.abs(year) < .005 ? 'has hardly changed'
                : `has ${year < 0 ? 'weakened' : 'strengthened'} ${(Math.abs(year) * 100).toFixed(0)}%`}${late}`];
  }
  const change = day.rate[now] - day.rate[0];
  return [`The RBI’s interest rate, ${day.rate[now].toFixed(2)}%`,
          (Math.abs(change) < .001 ? 'The same as a year before'
            : `${change < 0 ? 'Down' : 'Up'} from ${day.rate[0].toFixed(2)}% a year before`) + late];
}

let told = '';
const tipSpot = {of: '', left: false, box: null};
// `of` names what the words belong to. They choose a side of it once and keep to it, because the
// thing followed stands in the very middle of the screen, where a hair's breadth changes sides.
function placeTip(spot, title, line = '', gap = 13, of = '', trail = false) {
  const tip = $('tip');
  tip.classList.toggle('on', !!spot);
  if (!spot) { told = tipSpot.of = ''; tipSpot.box = null; return; }
  if (told !== title + line) {
    told = title + line;
    $('tip-title').textContent = title;
    $('tip-line').textContent = line;
  }
  const width = tip.offsetWidth, height = tip.offsetHeight;
  const fits = left => left ? spot.x - gap - width > 12 : spot.x + gap + width < innerWidth - 16;
  // At first, away from the middle of the screen, where the light is. The far worlds trail to the right.
  if (tipSpot.of !== of) Object.assign(tipSpot, {of, left: spot.x < innerWidth / 2 - 40 || trail});
  if (!fits(tipSpot.left) && fits(!tipSpot.left)) tipSpot.left = !tipSpot.left;
  const {left} = tipSpot;
  tip.style.textAlign = left ? 'right' : 'left';
  const x = Math.round(clamp(left ? spot.x - gap - width : spot.x + gap, 12, innerWidth - width - 12));
  // Clear of the words along the top.
  const key = $('legend').getBoundingClientRect(), top = x + width > key.left - 14 && x < key.right + 14 ? key.bottom + 14 : 12;
  const y = Math.round(clamp(spot.y + (!fits(left) ? gap : trail && !left ? 24 : -13), top, innerHeight - height - 104));
  tip.style.transform = `translate(${x}px, ${y}px)`;
  tipSpot.box = {x, y, width, height};
}

// Quiet names beside things: the sectors while the pointer moves, the nearest companies once one
// is among them, and what a ring says at its ends while it is pointed at.
// A name keeps its own label and its side for as long as it shows, so it never jumps, and where
// two would cover each other the one already there stays.
const MOST_NAMES = 22, labelled = new Map(), spare = [];
const AWAY = 2.2, gone = new Map();   // seconds a name that had to go stays away, so that it never blinks

function wantedNames(inside) {
  const out = [], close = closeness(), about = subject();
  if (inside < .9 || !arrived() || system.again >= 0) return out;
  if (about.kind === 'rupee' || about.kind === 'rate') {
    const ring = about.kind === 'rupee' ? 0 : 1, list = system.day_[about.kind];
    const say = (k, text) => {
      const s = projectInside(...onRing(ring, k));
      if (s && s.w > 1) out.push({...s, text, key: `${ring} ${text}`, light: .95, gap: 14});
    };
    if (!ring) {
      say(0, `a year before, ${list[0].toFixed(2)}`);
      say(YEAR - 1, `that day, ${list[YEAR - 1].toFixed(2)}`);
    } else for (let k = 0, from = 0; k <= YEAR; k++) {
      if (k < YEAR && Math.abs(list[k] - list[from]) < .001) continue;
      if (k - from > 9) say(Math.round((from + k - 1) / 2), `${list[from].toFixed(2)}%`);
      from = k;
    }
    return out;
  }
  const lit = document.body.classList.contains('near') ? 1 : 0, sun = projectInside(0, sunHeight(), 0);
  const hidden = s => sun && s.w > sun.w && Math.hypot(s.x - sun.x, s.y - sun.y) < pixelsAt(SUN, sun.w);
  planets.forEach((p, id) => {
    const s = projectInside(p.x, p.y, p.z);
    if (s && !hidden(s) && !(about.kind === 'sector' && about.id === id)) {
      out.push({...s, text: SECTORS[id], key: `sector ${id}`, light: Math.max(lit * .75, close * .9),
                gap: pixelsAt(PLANET, s.w) + 9, first: true});
    }
  });
  for (const w of worlds) {
    // Their figures, while one of the two is what is looked at.
    if (w.shown && (about.kind === w.kind || following.kind === w.kind && close > .5)) {
      const {list} = system.day_.slow[w.kind];
      for (let k = 0; k < list.length; k++) {
        const {from, value} = list[list.length - 1 - k], s = projectInside(...onDash(w, k));
        const text = `${w.kind === 'growth' ? quarterOf(from, 'short') : monthOf(from, 'short')} ${value.toFixed(1).replace('-', '−')}%`;
        if (s) out.push({...s, y: s.y - 13, text, key: `${w.kind} ${from}`, light: .85, gap: 0, middle: true});
      }
    }
    const s = w.shown && about.kind !== w.kind && projectInside(w.x, w.y, w.z);
    if (s) {
      out.push({...s, text: w.kind === 'growth' ? 'Growth' : 'Inflation', key: w.kind, light: lit * .75,
                gap: pixelsAt(WORLD, s.w) * 1.75 + 7, first: true, leftward: true});
    }
  }
  if (close > .3) {
    const reach = camera.dist / SCALE * 1.25;
    for (const c of crowd.slots) {
      const s = !(about.kind === 'company' && about.id === c.id) && projectInside(c.x, c.y, c.z);
      if (s && s.w < reach && s.x > 0 && s.x < innerWidth && s.y > 14 && s.y < innerHeight - 14) {
        out.push({...s, text: COMPANIES[c.id], key: `company ${c.id}`, gap: pixelsAt(BODY, s.w) + 8,
                  light: .85 * smooth(.3, .8, close) * smooth(reach, reach * .7, s.w)});
      }
    }
  }
  return out;
}

function placeNames(inside) {
  const wanted = wantedNames(inside);
  if (!wanted.length && !labelled.size) return;
  // What is already written keeps its place clear.
  const placed = tipSpot.box ? [tipSpot.box] : [];
  for (const id of ['heading', 'actions', 'legend', 'ask']) {
    if (id !== 'ask' || $('ask').classList.contains('open')) placed.push($(id).getBoundingClientRect());
  }
  const rank = name => (name.first ? 0 : 1) + (labelled.has(name.key) ? 0 : 2 + name.w);
  wanted.sort((a, b) => rank(a) - rank(b));
  const shown = new Set();
  const bodies = wanted.filter(name => name.first || name.gap > 15)
    .map(({x, y, key, gap}) => ({key, x: x - gap + 7, y: y - gap + 7, width: 2 * gap - 14, height: 2 * gap - 14}));
  const sun = inside && enough() && projectInside(0, sunHeight(), 0);
  if (sun) { const r = pixelsAt(SUN, sun.w); bodies.push({key: 'sun', x: sun.x - r, y: sun.y - r, width: 2 * r, height: 2 * r}); }
  for (const {x, y, text, key, light, gap, first, leftward = false, middle} of wanted) {
    if (shown.size >= MOST_NAMES || light < .03) continue;
    let label = labelled.get(key);
    const fresh = !label;
    if (fresh && phase - gone.get(key) < AWAY) continue;
    if (fresh) {
      label = spare.pop() || $('names').appendChild(document.createElement('span'));
      if (label.textContent !== text) label.textContent = text;
      label.left = false;
    }
    const width = label.offsetWidth, near = fresh ? 9 : 0;          // a newcomer needs more room
    const beside = left => ({x: middle ? x - width / 2 : left ? x - gap - width : x + gap, y: y - 9, width, height: 18});
    const clear = (box, things) => box.x > 8 && box.x + width < innerWidth - 8 && things.every(p =>
      box.x >= p.x + p.width + near || p.x >= box.x + width + near || box.y >= p.y + p.height + near || p.y >= box.y + 18 + near);
    // A new name takes the side where it covers nothing. One already shown never changes sides: if
    // its place is taken it goes, and comes back a little later where there is room.
    const sides = middle ? [[false, true]]
      : fresh ? [[leftward, true], [!leftward, true], ...(first ? [[leftward], [!leftward]] : [])] : [[label.left]];
    const side = sides.find(([left, bare]) => clear(beside(left), bare ? [...placed, ...bodies.filter(b => b.key !== key)] : placed));
    if (!side) { if (fresh) spare.push(label); continue; }
    label.left = side[0];
    const box = beside(label.left);
    placed.push(box);
    shown.add(key);
    labelled.set(key, label);
    label.style.opacity = light;
    label.style.transform = `translate(${box.x.toFixed(1)}px, ${box.y.toFixed(1)}px)`;
  }
  for (const [key, label] of labelled) {
    if (shown.has(key)) continue;
    const still = wanted.find(w => w.key === key);
    if (still && !still.middle) {
      const x = label.left ? still.x - still.gap - label.offsetWidth : still.x + still.gap;
      label.style.transform = `translate(${x.toFixed(1)}px, ${(still.y - 9).toFixed(1)}px)`;
    }
    label.style.opacity = 0;
    labelled.delete(key);
    if (still && still.light >= .03) gone.set(key, phase); else gone.delete(key);
    spare.unshift(label);         // the longest gone is used first, so none is taken while it fades
  }
}

// ---- where one is, in one line ----

const TITLES = {'2013 slide': 'The slide of 2013', '2020 crash': 'The crash of 2020', 'Last year': 'The last year'};
const NAME = `Observatory ${DAYS[0][0].slice(0, 4)}–${DAYS[N - 1][0].slice(2, 4)}`;
const HOW = matchMedia('(hover: none)').matches ? 'Tap one to go in' : 'Point at one and scroll';
document.title = NAME;

function whereabouts() {
  if (building) return [formatDate(DAYS[Math.floor(head)][0]), 'Every trading day, in the order they came'];
  if (pick >= 0 && deepness() > .5) {
    const title = longDate(DAYS[pick][0]);
    if (!enough()) return [title, `The market ${moved(Math.expm1(DAYS[pick][3]))}. Its companies are still being downloaded`];
    if (system.again >= 0) return [title, 'From the close before to the close of the day'];
    if (!arrived()) return [title, ' '];
    const day = system.day_, n = day.crowd.count;
    return [title, `The market ${moved(day.move)}. ${n ? `${day.up === n ? 'All' : day.up || 'None'} of ${n} companies rose` : ''}`];
  }
  // Once a day has been opened, there is no need to say how.
  if (period === PERIODS[0]) return [NAME, visited ? ' ' : `Each star is a trading day. ${HOW}`];
  return [TITLES[period.name] || period.name.replace('–', ' to 20'),
          `${count(last - first + 1)} days recorded in full, ${formatDate(DAYS[first][0])} to ${formatDate(DAYS[last][0])}`];
}

function updateLabels() {
  const deep = deepness(), inside = insideness(), body = document.body.classList;
  body.toggle('near', idle < 5 || attended());
  body.toggle('finding', finderOpen());
  body.toggle('day', pick >= 0 && deep > .5);
  body.toggle('rest', idle > 8 && !building && !attended());
  const [title, line] = whereabouts();
  setText($('place'), title);
  setText($('line'), line);
  $('previous').disabled = pick === 0;
  $('next').disabled = pick === N - 1;
  $('replay').classList.toggle('on', building || visiting() && enough() && !arrived());
  $('find').classList.toggle('on', finderOpen());
  $('home').classList.toggle('on', period === PERIODS[0] && !finderOpen() && !building);

  const fade = unfolded >= 1 && !finderOpen() && !typed ? smooth(.35, 0, deep) : 0;
  for (const {day, label} of MARKS) {
    const spot = starOnScreen(day);
    const covered = spot && hover >= 0 && starDistance(hover, spot.x, spot.y + 14) < 90;
    label.style.opacity = spot && !covered && spot.y < innerHeight - 80 && head >= day && day >= first && day <= last ? .7 * fade : 0;
    if (spot) {
      const x = clamp(spot.x, Math.min(50, spot.x + 200), Math.max(innerWidth - 50, spot.x - 200));
      label.style.transform = `translate(calc(${x}px - 50%), ${spot.y + 14}px)`;
    }
  }
  placeYears(fade);
  updateGuide();

  const spot = hover >= 0 && hover !== pick && inside < .5 ? starOnScreen(hover) : null;
  $('ring').style.visibility = spot ? 'visible' : 'hidden';
  if (spot) $('ring').style.transform = `translate(${spot.x}px, ${spot.y}px)`;
  placeNames(inside);
  const about = subject(), {kind, id} = about;
  if (!kind) {
    return placeTip(spot, spot && formatDate(DAYS[hover][0]),
                    spot ? `The market ${moved(Math.expm1(DAYS[hover][3]))}` : '', 13, `star ${hover}`);
  }
  const at = NEAR[kind] ? projectInside(...bodyAt(about)) : {x: pointer.x, y: pointer.y, w: 6};
  // On the way to a thing, its words wait until it is in the window.
  if (!at || at.x < 0 || at.y < 0 || at.x > innerWidth || at.y > innerHeight) return placeTip(null);
  const size = {sun: SUN * 1.25, sector: PLANET, company: BODY, inflation: WORLD * 1.75, growth: WORLD * 1.75}[kind];
  placeTip(at, ...describe(about), size ? pixelsAt(size, at.w) + 14 : 18, `${kind} ${id}`, !!SLOW[kind]);
}
