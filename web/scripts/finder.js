'use strict';

// Finding a day without knowing when the market was open: one year at a glance, showing only the
// days it traded, in the colour of how violent they were. Clicking one flies there.

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const DAY_OF = new Map(DAYS.map((day, i) => [day[0], i]));
const FIRST_YEAR = Number(DAYS[0][0].slice(0, 4)), LAST_YEAR = Number(DAYS[N - 1][0].slice(0, 4));
const LEFT_OUT = SYSTEMS.leftOut || {};   // days that traded, but were not recorded in full
let finderYear = 0;

const finderOpen = () => $('finder').classList.contains('open');
const closeFinder = () => $('finder').classList.remove('open');
const weekday = date => WEEKDAYS[new Date(date + 'T00:00:00Z').getUTCDay()];
const fullDate = date => `${weekday(date)} ${formatDate(date)}`;

function aboutDate(date) {
  const i = DAY_OF.get(date);
  if (i !== undefined) return `${weekday(date)} ${longDate(date)}. The market ${moved(Math.expm1(DAYS[i][3]))}`;
  if (date < DAYS[0][0] || date > DAYS[N - 1][0]) return `${fullDate(date)}, outside the record`;
  if (LEFT_OUT[date]) return `${fullDate(date)}, left out, because ${LEFT_OUT[date]}`;
  const weekend = {Sat: 'a Saturday, ', Sun: 'a Sunday, '}[weekday(date)] || '';
  return `${fullDate(date)}, ${weekend}no trading recorded`;
}

function make(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

// One row for a month, holding only the days the market traded, each numbered with its date.
function monthRow(year, month, marked) {
  const start = `${year}-${String(month).padStart(2, '0')}`;
  const row = make('div', month === marked ? 'month marked' : 'month');
  row.append(make('p', '', new Date(start + '-01T00:00:00Z')
    .toLocaleDateString('en-GB', {month: 'short', timeZone: 'UTC'}).slice(0, 3)));
  const dates = DAYS.slice(indexOn(start)).map(day => day[0]).filter(date => date.startsWith(start));
  // A day left out keeps its place, unlit, and says why when it is pointed at.
  for (const date of [...dates, ...Object.keys(LEFT_OUT).filter(date => date.startsWith(start))].sort()) {
    const i = DAY_OF.has(date) ? DAY_OF.get(date) : -1;
    const cell = make(i < 0 ? 'span' : 'button', i >= 0 && i === pick ? 'here' : '', Number(date.slice(8)));
    cell.dataset.date = date;
    if (i < 0) { row.append(cell); continue; }
    cell.style.color = colourOf(HEAT[i]);
    cell.setAttribute('aria-label', aboutDate(date));
    cell.onclick = () => { closeFinder(); visitDay(i); };
    row.append(cell);
  }
  return row.childElementCount > 1 ? row : null;
}

const PICK = 'Pick a day, or type a date';
function tellFinder(line = PICK, hint = '') {
  const [about] = $('finder').getElementsByClassName('about');
  if (!about) return;
  setText(about, line); setText(about.nextSibling, hint);
}

function openFinder(year, month = 0) {
  finderYear = clamp(year || Number(DAYS[visiting() ? pick : period.last][0].slice(0, 4)), FIRST_YEAR, LAST_YEAR);
  const years = make('div', 'years');
  for (let y = FIRST_YEAR; y <= LAST_YEAR; y++) {
    const button = make('button', y === finderYear ? 'on' : '', y);
    button.onclick = () => openFinder(y);
    years.append(button);
  }
  const months = make('div', 'months');
  months.append(...Array.from({length: 12}, (_, m) => monthRow(finderYear, m + 1, month)).filter(Boolean));
  // The day pointed at is named at the top. Otherwise it says what can be done.
  const about = make('p', 'about', PICK), hint = make('p', 'hint', '');
  months.onpointerover = event => { if (event.target.dataset.date) tellFinder(aboutDate(event.target.dataset.date)); };
  months.onpointerleave = () => tellFinder();
  months.addEventListener('focusin', months.onpointerover);
  $('finder').replaceChildren(make('div', 'page'));
  $('finder').firstChild.append(years, about, hint, months);
  $('finder').classList.add('open');
}

$('find').onclick = () => finderOpen() ? closeFinder() : openFinder();
// A click beside the days puts them away.
$('finder').onclick = event => { if (!event.target.closest('button')) closeFinder(); };
