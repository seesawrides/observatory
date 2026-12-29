'use strict';

// The guide says what you are looking at, wherever you are. It never says why the market moved.

const count = n => n.toLocaleString('en-GB');
const share = test => Math.floor(100 * DAYS.filter(test).length / N);

// Inflation and growth, and whether the figures shown had come out by that day.
function slowWords(date) {
  const names = {inflation: 'inflation', growth: 'economic growth'};
  const here = Object.keys(names).filter(kind => system.day_.slow[kind]);
  if (!here.length) return '';
  const newest = kind => { const {list} = system.day_.slow[kind]; return list[list.length - 1].published; };
  const called = kinds => kinds.map(kind => names[kind]).join(' and ');
  // Three cases, and the two worlds can differ: already out, out later, or never published at all.
  const known = here.filter(kind => newest(kind) && date >= newest(kind)), never = here.filter(kind => !newest(kind));
  const later = here.filter(kind => newest(kind) && date < newest(kind)), both = here.length === 2;
  const when = [
    known.length ? `The newest ${called(known)} ${known.length > 1 ? 'figures were' : 'figure was'} already out that day.` : '',
    later.length ? `The newest ${called(later)} ${later.length > 1 ? 'figures were' : 'figure was'} not known that day, and came out later.` : '',
    never.length ? `No ${called(never)} rate was published for that month, so it is worked out from the price index.` : ''].filter(Boolean).join(' ');
  const each = here.map(kind => kind === 'inflation' ? 'month' : 'quarter').join(' or ');
  return `
    <dt>The far worlds</dt><dd>${both ? 'Inflation and economic growth' : here[0] === 'inflation' ? 'Inflation'
      : 'Economic growth'} over a year. Each dash behind ${both ? 'them' : 'it'} is one ${each}, never one day. ${when}</dd>`;
}

function explainDay(i) {
  const day = DAYS[i], {belowPeak} = facts(day);
  const bigger = DAYS.filter(d => Math.abs(d[3]) > Math.abs(day[3])).length;
  const size = bigger === 0 ? 'No day here moved more.'
    : bigger < N / 10 ? `Only ${count(bigger)} of ${count(N)} days moved more.`
    : bigger > N * .9 ? `One of the quietest days: ${Math.floor(100 * bigger / N)}% moved more.`
    : `An ordinary size: ${Math.floor(100 * bigger / N)}% of days moved more.`;
  const own = `<b>${longDate(day[0])}</b>
    <p>The market ${moved(Math.expm1(day[3]))}. ${size} It had been swinging more than on ${share(d => d[1] < day[1])}% of days, and ${belowPeak < .05
      ? 'stood at its highest close so far' : `stood ${belowPeak.toFixed(1)}% below its highest close`}.</p>`;
  if (!enough()) return `${own}<p>What lies inside this day is still being downloaded.</p>`;
  return `${own}<p class="how">Point at anything, and scroll or click to go up to it. The arrow keys travel to the day before and after.</p><dl>
    <dt>Height</dt><dd>How far something moved since the day before. Above rose, below fell.</dd>
    <dt>Distance from the sun</dt><dd>How loosely it had been moving with the market. In a panic everything is pulled in.</dd>
    <dt>The sun</dt><dd>The market, as the NIFTY 500. Its rays reach further when fear, as India VIX, is high.</dd>
    <dt>The planets</dt><dd>Nine sectors, each trailing its last ${PATH} trading days. Threads join those that moved alike.</dd>
    <dt>The small worlds</dt><dd>${count(system.day_.crowd.count)} companies. Go closer for their names.</dd>
    <dt>The outer rings</dt><dd>Each is one year. The ribbon is the rupee, which sinks as it weakens. The other is the RBI’s interest rate.</dd>${slowWords(day[0])}
    <dt>Colour</dt><dd>Red and amber are calm, blue-white is violent. It never means up or down.</dd></dl>`;
}

function explainSky() {
  if (period === PERIODS[0]) return `<b>Each star is one trading day</b>
    <p>Further right was more violent. Lower was further below the market’s highest close. Nearer is newer.</p>
    <p>Red and amber are calm, blue-white is violent. Colour never means up or down.</p>
    <p>The glow is where days gather. Only days recorded in full are here, down to every company.</p>
    <p class="how">Point at a star until it is ringed, then scroll, and that day opens. Drag to look around. Type any date to fly there. Replay shows the days arriving one by one.</p>`;
  const days = DAYS.slice(first, last + 1), moves = days.map(d => facts(d).move);
  const worst = days[moves.indexOf(Math.min(...moves))], best = days[moves.indexOf(Math.max(...moves))];
  return `<b>${whereabouts()[0]}</b>
    <p>${count(days.length)} days are lit. The rest are dimmed.</p>
    <p>${count(moves.filter(m => Math.abs(m) > 2).length)} of them moved more than 2%.</p>
    <p>The worst was ${longDate(worst[0])}, when the market ${moved(facts(worst).move / 100)}. The best was ${longDate(best[0])}, when it ${moved(facts(best).move / 100)}.</p>
    <p class="how">Point at one star and scroll to go into it.</p>`;
}

const explainFinder = () => `<b>Finding a day</b>
    <p>Every number is a day the market traded, in the colour of how violent it was. The grey ones were not recorded in full.</p>
    <p class="how">You can also just type a date, a month or a year, then press Enter.</p>`;

let guided = '';
function updateGuide() {
  if (!$('guide').classList.contains('open')) return;
  const inside = pick >= 0 && deepness() > .5;
  const level = finderOpen() ? 'finder' : inside ? `day ${pick}` : `sky ${period.name}`;
  if (level === guided) return;
  guided = level;
  $('guide').innerHTML = finderOpen() ? explainFinder() : inside ? explainDay(pick) : explainSky();
}

function showGuide(open) {
  $('guide').classList.toggle('open', open);
  $('guide-toggle').classList.toggle('on', open);
  document.body.classList.toggle('guided', open);
  guided = '';
  updateGuide();
}
const closeGuide = () => showGuide(false);
$('guide-toggle').onclick = () => showGuide(!$('guide').classList.contains('open'));
