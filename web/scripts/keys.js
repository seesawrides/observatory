'use strict';

// Arrow keys step through the days. Typing a date opens one quiet line, and Enter flies there.
// A month or a year opens its calendar. The ` key shows the frame rate.

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
let typed = '', fading = 0, stepped = 0;

// Day first ("23/3/2020", "23 march 2020") or year first ("2020-03-23"). A month or a year alone
// means its first day. Returns {date: 'YYYY-MM-DD', whole} or null for anything that is not a date.
function readDate(text) {
  // "25th of March" reads as "25 march".
  const plain = text.toLowerCase().replace(/(\d)(st|nd|rd|th)\b/g, '$1').replace(/\bof\b/g, ' ');
  const parts = plain.match(/\d+|[a-z]+/g) || [];
  const words = parts.filter(p => /[a-z]/.test(p)), numbers = parts.filter(p => /\d/.test(p));
  let year, month, day;
  if (words.length) {
    month = MONTHS.indexOf(words[0].slice(0, 3)) + 1;
    if (words.length > 1 || !month || numbers.length < 1 || numbers.length > 2) return null;
    // "23 march" has no year, and must not be read as March 2023.
    if (numbers.length === 1 && numbers[0].length !== 4) return null;
    year = numbers.pop(); day = numbers[0];
  } else if (numbers.length && numbers[0].length === 4) {
    [year, month, day] = numbers;
  } else if (numbers.length === 2 || numbers.length === 3) {
    year = numbers.pop(); month = numbers.pop(); day = numbers[0];
  } else return null;
  if (numbers.length > 3 || !/^(\d\d|\d{4})$/.test(year)) return null;
  const whole = day !== undefined;
  const [y, m, d] = [year.length === 2 ? 2000 + Number(year) : Number(year), Number(month || 1), Number(day || 1)];
  const real = new Date(Date.UTC(y, m - 1, d));
  if (real.getUTCMonth() !== m - 1 || real.getUTCDate() !== d) return null;
  return {date: real.toISOString().slice(0, 10), whole};
}

// What Enter would do with a date: {text, day} or {text, month} or {text} alone.
function resolve(text) {
  const wanted = readDate(text);
  if (!wanted) return {text: 'a date, such as 25 march 2021'};
  const {date, whole} = wanted, start = DAYS[0][0], end = DAYS[N - 1][0];
  const [year, month] = date.split('-').map(Number);
  let i = indexOn(date);
  // A month or a year counts as inside the record if any of its days are.
  const inside = whole ? date >= start && date <= end : year >= FIRST_YEAR && year <= LAST_YEAR;
  if (!inside) return {text: `the record runs from ${formatDate(start)} to ${formatDate(end)}`};
  if (!whole) {
    const named = /[a-z]|\d\D+\d/i.test(text);
    return {text: `see the days of ${named ? new Date(date + 'T00:00:00Z')
              .toLocaleDateString('en-GB', {month: 'long', year: 'numeric', timeZone: 'UTC'}) : year}`,
            year, month: named ? month : 0};
  }
  if (DAY_OF.has(date)) return {text: fullDate(date), day: i};
  const apart = j => Math.abs(Date.parse(DAYS[j][0]) - Date.parse(date));
  if (i > 0 && apart(i - 1) < apart(i)) i--;
  const weekend = {Sat: 'Saturday', Sun: 'Sunday'}[weekday(date)];
  const closed = LEFT_OUT[date] ? `${fullDate(date)} is left out, because ${LEFT_OUT[date]}`
    : weekend ? `${formatDate(date)} was a ${weekend}, no trading recorded` : `no trading recorded on ${fullDate(date)}`;
  return {text: `${closed}. The nearest is ${fullDate(DAYS[i][0])}`, day: i};
}

function say(line, hint, lasts) {
  clearTimeout(fading);
  if (finderOpen()) { tellFinder(line, hint); fading = setTimeout(hush, lasts); return; }
  setText($('ask-line'), line);
  setText($('ask-hint'), hint);
  $('ask').classList.add('open');
  fading = setTimeout(hush, lasts);
}

function hush() {
  clearTimeout(fading);
  typed = '';
  tellFinder();
  $('ask').classList.remove('open');
}

function preview() {
  const found = resolve(typed);
  say(typed, found.day !== undefined || found.year ? `${found.text}. Press Enter` : found.text, 8000);
}

function flyTo(text) {
  const found = resolve(text);
  if (found.year) { hush(); return openFinder(found.year, found.month); }
  if (found.day === undefined) return say(text, found.text, 4000);
  closeFinder();
  visitDay(found.day);
  say(found.text, '', 3500);
}

addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  const {key} = event;
  if (typed) {
    if (key === 'Escape') hush();
    else if (key === 'Enter') { const text = typed; typed = ''; flyTo(text); }
    else if (key === 'Backspace') { typed = typed.slice(0, -1); typed ? preview() : hush(); }
    else if (key.length === 1 && /[0-9a-z /.,-]/i.test(key)) { if (typed.length < 24) { typed += key; preview(); } }
    else return;
    // So that Enter or space does not also press a button that still has focus.
    event.preventDefault();
  } else if (key === '`') $('meter').classList.toggle('open');
  else if (/^[0-9a-z]$/i.test(key)) {
    // A button clicked earlier would otherwise be pressed again by a typed space.
    document.activeElement.blur();
    event.preventDefault();
    typed = key;
    preview();
  }
  else if (key === 'ArrowLeft' || key === 'ArrowRight') {
    event.preventDefault();
    if (event.repeat && performance.now() - stepped < 140) return;
    stepped = performance.now();
    closeFinder();
    stepDay(key === 'ArrowLeft' ? -1 : 1);
  } else if (key === 'Escape') finderOpen() ? closeFinder()
    : $('guide').classList.contains('open') ? closeGuide()
    : visiting() ? stepBack() : goHome();
});
