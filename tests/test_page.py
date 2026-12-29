"""The built page in a real Firefox: what is drawn, what is picked, and what is said."""

import base64
import json

import numpy as np
import pandas as pd
import pytest

from observatory import day_systems, page
from tests import firefox

pytestmark = pytest.mark.skipif(firefox.FIREFOX is None, reason="needs Firefox")

DAYS = 1480
LEFT_OUT = "2014-04-16"
CROWD = 120
FREEZE = "frozen = true; unfolded = 1; pointer.over = false;"


def synthetic():
    """Made-up days, enough to crowd, each with sectors, companies and rings inside. One day is left out."""
    rng = np.random.default_rng(3)
    dates = np.arange("2012-04-02", "2018-01-01", dtype="datetime64[D]")
    dates = [str(d) for d in dates[np.is_busday(dates)] if str(d) != LEFT_OUT][:DAYS]
    vol = -4.6 + 0.5 * np.sin(np.arange(DAYS) / 90) + rng.normal(0, 0.1, DAYS)
    depth = -np.abs(0.25 * np.sin(np.arange(DAYS) / 200) + rng.normal(0, 0.02, DAYS))
    days = [[d, round(v, 3), round(p, 3), round(r, 4)]
            for d, v, p, r in zip(dates, vol, depth, rng.normal(0, 0.01, DAYS))]

    sessions = pd.bdate_range("2011-01-03", dates[-1])
    names, long = list(day_systems.SECTORS), len(sessions)
    walk = lambda size, columns: pd.DataFrame(rng.normal(0, size, (long, len(columns))), sessions, columns)
    found = {"market": walk(.01, ["m"])["m"], "sectors": walk(.02, names),
             "bound": (walk(.2, names) + .5).clip(-.9, .95), "fear": walk(3, ["f"])["f"].abs() + 12,
             "rupee": 45 + walk(.1, ["r"])["r"].cumsum().clip(-9, 20),
             "rate": pd.Series(6 + .25 * (np.arange(long) // 90 % 4), sessions),
             "until": {"rupee": dates[-3], "rate": dates[-1]}}
    companies = {
        "dates": np.array(dates), "start": np.arange(DAYS + 1) * CROWD,
        # Ten of 130 are missing on any day, and not the same ten.
        "company": np.concatenate([np.sort((np.arange(CROWD) + i) % 130) for i in range(DAYS)]),
        "move": rng.normal(0, 250, DAYS * CROWD).round().astype(int), "bond": rng.integers(-20, 95, DAYS * CROWD),
        "names": np.array([f"Made Up Number {i}" for i in range(130)]),
    }
    # Growth ends early, so the last days hold a figure from before their own quarter.
    months = [str(m) for m in np.arange("2011-01", "2018-01", dtype="datetime64[M]")]
    due = lambda month, after: str((pd.Timestamp(month) + pd.DateOffset(months=after, days=13)).date())
    # One month was never published as a rate, and the first years came out later, all at once.
    out = lambda month: "" if month == "2016-02" else "2016-05-12" if month < "2015" else due(month, 1)
    slow = {"inflation": [[m, round(5 + 3 * np.sin(i / 6.9), 2), out(m), int(m < "2015")]
                          for i, m in enumerate(months)],
            "growth": [[m, -12.5 if m == "2016-01" else 6.0 + i % 5 / 2, due(m, 5), 0]
                       for i, m in enumerate(months[:-9:3])]}
    return days, *day_systems.pack(found, companies, dates, {LEFT_OUT: "a sector is missing"}, slow)


@pytest.fixture(scope="module")
def browser(tmp_path_factory):
    path = tmp_path_factory.mktemp("page") / "observatory.html"
    path.write_text(page.assemble(*synthetic()), encoding="utf-8")
    with firefox.Firefox() as f:
        f.url = path.as_uri()
        yield f


@pytest.fixture
def sky(browser):
    browser.open(browser.url)
    browser.run(FREEZE)
    return browser


CAMERAS = [(0.34, 0.12, 3.6), (-1.1, 0.5, 2.2), (2.6, -0.7, 1.2)]


def look(sky, camera, time):
    yaw, pitch, dist = camera
    sky.run(f"""Object.assign(goal, {{yaw: {yaw}, pitch: {pitch}, dist: {dist}}});
        for (let i = 0; i < 60; i++) step(.05); time = {time}; step(0);""")


@pytest.mark.parametrize("time", [0, 37.5, 400])
@pytest.mark.parametrize("camera", CAMERAS)
def test_a_star_is_drawn_exactly_where_it_is_picked(sky, camera, time):
    """Draw single stars and compare the middle of their lit pixels with the place used for picking."""
    look(sky, camera, time)
    gaps = sky.run("""
        const found = [];
        for (let i = 40; i < N && found.length < 12; i += 97) {
          const spot = starOnScreen(i);
          if (!spot || spot.x < 30 || spot.y < 30 || spot.x > innerWidth - 30 || spot.y > innerHeight - 30) continue;
          refill(liveBuffer, live);
          gl.bindFramebuffer(gl.FRAMEBUFFER, null);
          gl.viewport(0, 0, canvas.width, canvas.height);
          gl.disable(gl.BLEND);
          gl.clearColor(0, 0, 0, 1);
          gl.clear(gl.COLOR_BUFFER_BIT);
          gl.bindVertexArray(starLayout);
          use('star', {view, head: 1e6, first: i, last: i, chosen: -1, focus: 0, sunk: 0, middle: [0, 0, 0], phase: 0,
                       density, unfolded: 1, dim: 1, halo: 0});
          gl.drawArrays(gl.POINTS, i, 1);
          const px = new Uint8Array(canvas.width * canvas.height * 4);
          gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, px);
          let x = 0, y = 0, n = 0;
          for (let k = 0; k < px.length; k += 4) if (px[k]) {
            x += (k / 4) % canvas.width + .5; y += canvas.height - Math.floor(k / 4 / canvas.width) - .5; n++;
          }
          found.push(n ? Math.hypot(x / n / density - spot.x, y / n / density - spot.y) : 999);
        }
        return found;""")
    assert len(gaps) >= 5
    assert max(gaps) < 1


@pytest.mark.parametrize("camera", CAMERAS)
def test_the_star_under_the_mouse_is_the_one_visited(sky, camera):
    look(sky, camera, 12.0)
    targets = sky.run("""return [...Array(N).keys()].filter(i => i % 131 === 7)
        .map(i => ({i, ...starOnScreen(i)}))
        .filter(s => s.x > 330 && s.x < innerWidth - 60 && s.y > 110 && s.y < innerHeight - 90)
        .slice(0, 4)""")
    assert targets
    for target in targets:
        x, y = round(target["x"]), round(target["y"])
        sky.move(5, 400)
        sky.run("step(0)")
        sky.move(x, y)
        ringed = sky.run("step(0); return hover")
        gap = sky.run(f"return [starDistance({ringed}, {x}, {y}), starDistance({target['i']}, {x}, {y})]")
        assert gap[0] <= gap[1] + 1, "something clearly nearer was passed over"

        sky.click(x, y)
        assert sky.run("return pick") == ringed
        centre = sky.run("""for (let i = 0; i < 80; i++) step(.05);
            const s = projectInside(0, sunHeight(), 0);
            return Math.abs(s.x - innerWidth / 2) + Math.max(0, Math.abs(s.y - innerHeight * .46) - 90)""")
        assert centre < 0.5
        assert sky.run("return $('place').textContent === longDate(DAYS[pick][0])")
        sky.run("leaveDay(); pick = -1")
        look(sky, camera, 12.0)


def test_hover_does_not_flicker_while_the_stars_drift(sky):
    look(sky, CAMERAS[0], 0)
    spot = sky.run("return starOnScreen(600)")
    sky.move(spot["x"], spot["y"])
    changes = sky.run("""step(0); let changes = 0, held = hover;
        for (let i = 0; i < 600; i++) { step(1 / 60); if (hover !== held) { changes++; held = hover; } }
        return hover < 0 ? 999 : changes""")
    assert changes <= 1


def test_only_the_chosen_period_can_be_picked(sky):
    picked = sky.run("""first = 1000; last = 1100; step(0);
        return [...Array(60).keys()].map(k => starOnScreen(k * 20))
          .map(s => s ? nearestStar(s.x, s.y, first, last) : -1)""")
    assert all(i == -1 or 1000 <= i <= 1100 for i in picked)


def test_newer_days_lean_right_from_home(sky):
    """Compared at equal volatility, because volatility also moves stars sideways."""
    look(sky, CAMERAS[0], 0)
    lean = sky.run("""const shift = [];
        for (let i = 0; i < N - 800; i += 5) for (let j = i + 800; j < N; j += 5)
          if (Math.abs(DAYS[i][1] - DAYS[j][1]) < .02) shift.push(starOnScreen(j).x - starOnScreen(i).x);
        return [shift.length, shift.filter(s => s > 0).length]""")
    assert lean[0] > 50 and lean[1] == lean[0]


SETTLE = "for (let i = 0; i < 200; i++) step(.05);"


def test_everything_inside_a_day_stands_where_its_numbers_say(sky):
    companies, sectors, seen = sky.run(f"""visitDay(1001); {SETTLE}
        const day = readDay(1001), c = day.crowd;
        return [Array.from(c.who, (id, k) => {{ const s = crowd.of.get(id);
                  return [s.y - c.move[k] / 1e4 * RISE, Math.hypot(s.x, s.z) - reach(c.bond[k] / 100)]; }}),
                planets.map((p, i) => [p.y - day.planets[i].move * RISE,
                                       Math.hypot(p.x, p.z) - reach(day.planets[i].bound)]),
                [crowd.slots.length, day.up, c.move.filter(m => m > 0).length]]""")
    height, distance = np.abs(companies).T
    assert height.max() < 1e-4 and distance.max() < .011
    assert np.abs(sectors).max() < 1e-4
    assert seen[0] == CROWD and seen[1] == seen[2]


def test_what_moved_with_the_market_sits_closer(sky):
    distances = sky.run("return [.95, .6, .2, -.3].map(reach)")
    assert distances == sorted(distances) and distances[0] > .5


def test_the_numbers_shown_are_the_ones_packed(sky):
    days, systems, _ = synthetic()
    row = sky.run("""const d = readDay(700);
        return [DAYS[700][0], d.rupee[YEAR - 1], d.rate[YEAR - 1], d.rate[0], d.fear, d.move]""")
    k = systems["sessions"].index(row[0])
    series = np.frombuffer(base64.b64decode(systems["series"]), "<i2").reshape(-1, len(systems["sessions"]))
    assert row[0] == days[700][0]
    assert row[1:] == pytest.approx([series[-2, k] / 100, series[-1, k] / 100, series[-1, k - 249] / 100,
                                     series[-3, k] / 100, series[0, k] / 1e4])


def test_a_company_is_drawn_where_it_is_pointed_at_and_named(sky):
    spots = sky.run(f"""visitDay(1001); {SETTLE}
        return crowd.slots.map(c => ({{id: c.id, ...projectInside(c.x, c.y, c.z)}}))
          .filter(s => s.x > 60 && s.x < innerWidth - 60 && s.y > 60 && s.y < innerHeight - 110).slice(0, 25)""")
    right = 0
    for s in spots:
        sky.run(f"Object.assign(pointer, {{x: {s['x']}, y: {s['y']}, over: true, moved: true}})")
        kind, body, title = sky.run("step(0); return [pointed.kind, pointed.id, $('tip-title').textContent]")
        if kind == "company":
            assert title.startswith(f"Made Up Number {body} ")
        right += kind == "company" and body == s["id"]
    assert right > 15
    # The graphics card works out the same place on its own.
    gaps = sky.run("""const out = [];
        for (const [i, c] of crowd.slots.entries()) {
          const s = projectInside(c.x, c.y, c.z);
          if (i % 9 || s.x < 40 || s.y < 40 || s.x > innerWidth - 40 || s.y > innerHeight - 40) continue;
          gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height);
          gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
          const only = motes.slice(i * 4, i * 4 + 4), trait = moteTraits.slice(i * 3, i * 3 + 3);
          refill(moteBuffer, only); refill(moteTraitBuffer, trait);
          gl.bindVertexArray(moteLayout);
          use('mote', {view: systemView, screen: [canvas.width, canvas.height], density, time: 0, chosen: -1,
                       sun: [0, 0, 0, 1], light: 3, body: BODY * viewScale[1] * canvas.height});
          gl.drawArraysInstanced(gl.POINTS, 0, 1, 1);
          const w = 60, px = new Uint8Array(w * w * 4);
          const x0 = Math.round(s.x * density) - 30, y0 = canvas.height - Math.round(s.y * density) - 30;
          gl.readPixels(x0, y0, w, w, gl.RGBA, gl.UNSIGNED_BYTE, px);
          let x = 0, y = 0, n = 0;
          for (let k = 0; k < w * w; k++) if (px[k * 4] > 3) { x += k % w + .5; y += Math.floor(k / w) + .5; n++; }
          out.push(n ? Math.hypot(x0 + x / n - s.x * density, y0 + y / n - (canvas.height - s.y * density)) : 999);
        }
        return out""")
    assert len(gaps) > 4 and max(gaps) < 2


def test_the_rings_are_drawn_where_they_are_touched(sky):
    for ring, kind in ((0, "rupee"), (1, "rate")):
        gaps, said = sky.run(f"""visitDay(1001); goal.dist = .4; {SETTLE}
            gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height);
            gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
            gl.bindVertexArray(ringLayouts[{ring}]);
            use('ring', {{view: systemView, screen: [canvas.width, canvas.height], slim: SLIM.map(v => v * density),
                          turn: rings[{ring}].turn, radius: RINGS[{ring}], width: RING_WIDTH[{ring}], time,
                          grow: system.grow, silk: {1 - ring}, light: 9, lift: 1}});
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, YEAR * 2);
            const gaps = [], said = [], w = 41, px = new Uint8Array(w * w * 4);
            for (let k = 40; k < YEAR - 5; k += 7) {{
              const s = projectInside(...onRing({ring}, k));
              if (!s || s.x < 30 || s.y < 30 || s.x > innerWidth - 30 || s.y > innerHeight - 30) continue;
              const x0 = Math.round(s.x * density) - 20, y0 = canvas.height - Math.round(s.y * density) - 20;
              gl.readPixels(x0, y0, w, w, gl.RGBA, gl.UNSIGNED_BYTE, px);
              let near = 99;
              for (let j = 0; j < w * w; j++) {{
                if (px[j * 4] > 2) near = Math.min(near, Math.hypot(j % w - 20, Math.floor(j / w) - 20));
              }}
              gaps.push(near);
              said.push((ringAt(s.x, s.y) || {{}}).kind);
            }}
            return [gaps, said]""")
        assert len(gaps) > 8 and max(gaps) < 4
        assert said.count(kind) > .8 * len(said)


def test_what_the_rings_say(sky):
    rupee, rate = sky.run(f"visitDay(1001); {SETTLE} return ['rupee', 'rate'].map(kind => describe({{kind, id: 0}}))")
    value, year_ago, now, then = sky.run("""const d = readDay(1001);
        return [d.rupee[YEAR - 1], d.rupee[0], d.rate[YEAR - 1], d.rate[0]]""")
    assert rupee[0] == f"The rupee, {value:.2f} to the dollar" and f"A year before it was {year_ago:.2f}" in rupee[1]
    assert rate[0] == f"The RBI’s interest rate, {now:.2f}%" and f"{then:.2f}%" in rate[1]


def test_a_ring_without_a_record_is_not_drawn(browser, tmp_path):
    days, systems, crowd = synthetic()
    series = np.frombuffer(base64.b64decode(systems["series"]), "<i2").reshape(-1, len(systems["sessions"])).copy()
    series[-2] = day_systems.NONE
    path = tmp_path / "no_rupee.html"
    path.write_text(page.assemble(days, {**systems, "series": day_systems.packed(series)}, crowd), encoding="utf-8")
    browser.open(path.as_uri())
    known, touched = browser.run(FREEZE + f"""visitDay(1001); {SETTLE} draw();
        const s = projectInside(...onRing(0, 200));
        return [system.day_.known, (ringAt(s.x, s.y) || {{}}).kind === 'rupee']""")
    assert known == [False, True] and not touched
    assert browser.errors() == []


def test_no_name_runs_out_of_the_window(sky):
    past = sky.run(f"""visitDay(1001); {SETTLE} const out = [];
        for (const kind of ['rupee', 'rate']) for (let turn = 0; turn < 12; turn++) {{
          rings.forEach(ring => ring.turn += .5); pointed.kind = kind; pointed.id = 0; placeNames(1);
          for (const label of labelled.values()) {{
            const {{left, right}} = label.getBoundingClientRect();
            if (right > innerWidth && left < innerWidth - 20) out.push(label.textContent);
          }}
        }}
        return out""")
    assert past == []


def test_a_company_is_ranked_among_the_others_and_against_the_market(sky):
    for place, wanted in ((0, f"The biggest fall of {CROWD} companies"), (2, f"3rd worst of {CROWD} companies"),
                          (CROWD - 2, f"2nd best of {CROWD} companies"),
                          (CROWD - 1, f"The biggest rise of {CROWD} companies")):
        title, line, move, market = sky.run(f"""visitDay(1001); {SETTLE}
            const {{who, move}} = system.day_.crowd;
            const k = [...who.keys()].sort((a, b) => move[a] - move[b])[{place}];
            return [...describe({{kind: 'company', id: who[k]}}), move[k] / 1e4, system.day_.move]""")
        apart = abs(round((move - market) * 100, 1))
        assert f"{abs(move) * 100:.1f}%" in title and line.startswith(wanted)
        assert f"{apart:.1f} point" in line and ("better" if move > market else "worse") in line


def test_equal_moves_share_a_place(sky):
    said = sky.run("""return [
        placed(.3, [.3, .3, .1, 0], 'four'), placed(.1, [.3, .2, .1, .1, 0, -.1, -.2, -.3], 'eight'),
        placed(-.1, [-.1, -.2, -.3], 'three'), placed(0, [0, 0, 0], 'three'), placed(.1, [.2, .1, 0], 'three'),
        placed(-.0002, [-.0002, -.01], 'two'), ordinal(11), ordinal(22), ordinal(113), ordinal(103)]""")
    assert said == ["The biggest rise of four, level with one other", "3rd best of eight",
                    "The smallest fall of three", "One of three, which all moved alike",
                    "In the very middle of three", "The best of two", "11th", "22nd", "113th", "103rd"]


def test_a_sector_line_counts_the_days_it_went_with_the_market(sky):
    days, systems, _ = synthetic()
    said = sky.run(f"visitDay(1001); {SETTLE} return describe({{kind: 'sector', id: 4}})")
    series = np.frombuffer(base64.b64decode(systems["series"]), "<i2").reshape(-1, len(systems["sessions"]))
    k = systems["sessions"].index(days[1001][0])
    sector, market = (series[sky.run(f"return {row}"), k - 59:k + 1].astype(int)
                      for row in ("ROWS.move + 4", "ROWS.market"))
    assert f"on {(sector * market > 0).sum()} of the last 60 trading days" in said[1]
    assert "of the nine sectors" in said[1]


def test_slow_figures_are_shown_with_their_own_month_and_quarter(sky):
    slow = synthetic()[1]["slow"]
    for day in (700, 1001, 1010, 1300, DAYS - 1):
        date, words, heights, dashes = sky.run(f"""visitDay({day}); {SETTLE}
            return [DAYS[{day}][0], ['inflation', 'growth'].map(kind => describe({{kind, id: 0}})),
                    worlds.map(w => w.y / TALL * 100), worlds.map(w => system.day_.slow[w.kind].list.length)]""")
        month = [v for v in slow["inflation"] if v[0] <= date[:7]][-1]
        quarter = [v for v in slow["growth"] if v[0] <= date[:7]][-1]
        assert heights == pytest.approx([month[1], quarter[1]], abs=1e-6) and dashes == [12, 4]
        assert f"{month[1]:.1f}% in a year" in words[0][0]
        ends = pd.Timestamp(quarter[0]) + pd.DateOffset(months=2)
        assert f"{'shrank' if quarter[1] < 0 else 'grew'} {abs(quarter[1]):.1f}% in a year" in words[1][0]
        assert words[0][1].startswith(f"Inflation for {pd.Timestamp(month[0]):%B %Y}")
        assert words[1][1].startswith(f"Growth in {pd.Timestamp(quarter[0]):%B} to {ends:%B %Y}")
        # A figure that was not out yet says so, and when it came.
        for (start, _, published, again), line in zip((month, quarter), (words[0][1], words[1][1])):
            assert ("No rate was published for that month" in line) == (not published)
            out = pd.Timestamp(published or date)
            assert ("Not known that day" in line) == (date < published)
            if date < published:
                when = f"this series came out in {out:%B %Y}" if again else f"it came out around {out.day} {out:%B %Y}"
                assert when in line
    assert "the newest figure so far" in words[1][1]        # the last day here is long after the last quarter known


def test_a_held_rupee_says_when_it_was_last_recorded(sky):
    last, before = sky.run(f"""return [N - 1, N - 3].map(i => {{
        visitDay(i); {SETTLE}
        return ['rupee', 'rate'].map(kind => describe({{kind, id: 0}})[1]); }})""")
    assert "Last recorded on " + sky.run("return longDate(DAYS[N - 3][0])") in last[0]
    assert not any("Last recorded" in line for line in [last[1], *before])


def test_without_slow_figures_there_are_no_far_worlds(browser, tmp_path):
    days, systems, crowd = synthetic()
    path = tmp_path / "no_slow.html"
    path.write_text(page.assemble(days, {**systems, "slow": {}}, crowd), encoding="utf-8")
    browser.open(path.as_uri())
    shown, said = browser.run(FREEZE + f"""visitDay(1001); {SETTLE} draw(); $('guide-toggle').click();
        return [worlds.map(w => w.shown), $('guide').textContent]""")
    assert shown == [False, False] and "far worlds" not in said
    assert browser.errors() == []


def test_an_arrow_travels_to_another_star(sky):
    """The day folds into its sun, that sun leaves, another arrives, and nothing jumps on the way."""
    result = sky.run(f"""visitDay(1001); {SETTLE}
        const sun = () => projectInside(0, sunHeight(), 0), way = [];
        const turned = planets.map(p => p.angle), was = sun();
        stepDay(1);
        let worst = 0, before = sun(), smallest = 9, two = 0;
        for (let i = 0; i < 260 && trip.on; i++) {{
          const swapped = trip.swapped; step(1 / 60);
          const now = sun(); two += suns().length === 2;
          // When the days change places the measuring point moves to the other sun, and nothing on screen does.
          if (now && before && swapped === trip.swapped) {{
            worst = Math.max(worst, Math.hypot(now.x - before.x, now.y - before.y));
          }}
          before = now; smallest = Math.min(smallest, system.grow);
        }}
        {SETTLE}
        const c = readDay(1002).crowd, end = sun();
        const off = Array.from(c.who, (id, k) => Math.abs(crowd.of.get(id).y - c.move[k] / 1e4 * RISE));
        return {{pick, day: system.day, worst, smallest, two, back: Math.abs(end.x - was.x), off: Math.max(...off)}}""")
    assert result["pick"] == result["day"] == 1002
    assert result["off"] < 1e-4 and result["back"] < 1
    assert result["smallest"] < .05 and result["two"] > 60
    assert result["worst"] < 45


def test_later_days_lie_to_the_right(sky):
    ways = sky.run(f"""return [1, -1].map(by => {{
        visitDay(1001); {SETTLE} stepDay(by);
        for (let i = 0; i < 30; i++) step(1 / 60);
        const {{right}} = axesNow();
        return trip.way.reduce((sum, v, j) => sum + v * right[j], 0); }})""")
    assert ways[0] > 0 > ways[1]


def test_two_quick_presses_reach_the_second_day(sky):
    ended = sky.run(f"""visitDay(1001); {SETTLE}
        stepDay(1); for (let i = 0; i < 20; i++) step(1 / 60);
        stepDay(1); for (let i = 0; i < 70; i++) step(1 / 60);
        stepDay(-1); {SETTLE}
        return [pick, system.day, trip.on]""")
    assert ended == [1002, 1002, False]


def test_nowhere_to_go_before_the_first_day_or_after_the_last(sky):
    ends = sky.run(f"""return [0, N - 1].map(i => {{ visitDay(i); {SETTLE} stepDay(i ? 1 : -1); step(.05);
        return [pick === i, trip.on, $('previous').disabled, $('next').disabled]; }})""")
    assert ends == [[True, False, True, False], [True, False, False, True]]


def test_replay_never_changes_the_day(sky):
    during, after, day = sky.run(f"""visitDay(1001); {SETTLE}
        $('replay').click(); for (let i = 0; i < 24; i++) step(.05);
        const high = () => Math.max(...crowd.slots.map(c => Math.abs(c.y)));
        const during = [$('place').textContent, high() < .01]; {SETTLE}
        return [during, high() > .05, [pick, system.day]]""")
    assert during == [sky.run("return longDate(DAYS[1001][0])"), True] and after and day == [1001, 1001]


def test_words_beside_a_followed_thing_keep_their_side(sky):
    """What is followed stands in the very middle, where the least drift used to swap sides."""
    swaps = sky.run(f"""visitDay(1001); {SETTLE} let swaps = 0;
        for (const kind of ['company', 'sector', 'inflation']) {{
          const id = kind === 'company' ? crowd.slots[40].id : 0;
          goTo({{kind, id}}); {SETTLE}
          Object.assign(pointer, {{x: innerWidth / 2, y: innerHeight / 2, over: true, moved: true}}); step(0);
          let was = tipSpot.left, about = tipSpot.of;
          for (let i = 0; i < 400; i++) {{
            step(1 / 60);
            if (tipSpot.of === about && tipSpot.left !== was) swaps++;
            was = tipSpot.left; about = tipSpot.of;
          }}
          stepBack(); {SETTLE}
        }}
        return swaps""")
    assert swaps == 0


def test_company_names_do_not_flicker(sky):
    changes, names = sky.run(f"""visitDay(1001); {SETTLE} goTo({{kind: 'company', id: crowd.slots[40].id}}); {SETTLE}
        let changes = 0, was = new Map(); const seen = new Set();
        for (let i = 0; i < 600; i++) {{
          step(1 / 60);
          const now = new Map([...labelled].map(([key, label]) => [key, label.left]));
          for (const [key, left] of now) {{
            seen.add(key);
            if (was.has(key) ? was.get(key) !== left : i) changes++;
          }}
          was = now;
        }}
        return [changes, seen.size]""")
    assert names > 3 and changes <= names


def test_words_stay_while_the_pointer_rests_on_something(sky):
    x, y = sky.run("""const b = [...$('periods').children].at(-1).getBoundingClientRect();
        return [b.x + b.width / 2, b.y + b.height / 2]""")
    sky.move(5, 400)
    sky.move(x, y)
    waited = """for (let i = 0; i < 600; i++) step(.05);
        return ['near', 'rest'].map(name => document.body.classList.contains(name))"""
    assert sky.run(waited) == [True, False]
    sky.move(5, 700)
    assert sky.run(waited) == [False, True]


def test_going_from_anything_to_anything_breaks_nothing(sky):
    """What is gone to can lie behind the camera at first."""
    seen = sky.run(f"""visitDay(1001); {SETTLE} let seen = 0;
        const things = [['sun', 0], ['inflation', 0], ['growth', 0], ...planets.map((_, id) => ['sector', id]),
                        ...crowd.slots.slice(0, 6).map(c => ['company', c.id])];
        for (const a of things.slice(0, 6)) for (const b of things) {{
          for (const [kind, id] of [a, b]) {{
            goTo({{kind, id}});
            for (let i = 0; i < 40; i++) step(.05);
          }}
          seen += following.kind === b[0] && $('tip').classList.contains('on');
        }}
        return seen / 6 / things.length""")
    assert seen == 1
    assert sky.errors() == []


def test_every_way_in_is_one_word(sky):
    words = sky.run("return [...document.querySelectorAll('#actions button')].map(b => b.textContent)")
    assert words == ["Previous", "Next", "Back", "Home", "Finder", "Replay", "Guide"]
    title, periods = sky.run("return [document.title, $('periods').textContent]")
    assert title == "Observatory 2012–17" and periods == "2013 slideLast year"


def test_scrolling_goes_up_to_what_is_pointed_at_and_back(sky):
    spot = sky.run(f"visitDay(1001); {SETTLE} return projectInside(planets[3].x, planets[3].y, planets[3].z)")
    sky.move(spot["x"], spot["y"])
    went = sky.run(f"""step(0); const on = pointed.id;
        for (let i = 0; i < 30; i++) {{ zoom(.88); step(1 / 60); step(1 / 60); }} {SETTLE}
        const p = planets[on], s = projectInside(p.x, p.y, p.z), dist = goal.dist;
        const centred = Math.hypot(s.x - innerWidth / 2, s.y - innerHeight / 2) < 2;
        const near = [following.kind, following.id === on, centred, dist];
        stepBack(); {SETTLE} const whole = goal.dist === FULL_VIEW;
        stepBack(); {SETTLE}
        return [near, whole, visiting()]""")
    assert went == [["sector", True, True, .014], True, False]


def test_out_and_in_again_inside_a_day_returns_to_the_same_thing(sky):
    spot = sky.run(f"visitDay(1001); {SETTLE} return projectInside(planets[3].x, planets[3].y, planets[3].z)")
    sky.move(5, 5)          # the mouse may be resting there already, and would not report it
    sky.move(spot["x"], spot["y"])
    first, rest, second = sky.run(f"""step(0);
        const into = () => {{
          for (let i = 0; i < 30; i++) {{ zoom(.88); step(1 / 60); step(1 / 60); }} {SETTLE}
          return [following.kind, following.id]; }};
        const first = into(); while (goal.dist < .4) {{ zoom(1.13); step(1 / 60); }} {SETTLE}
        return [first, goal.dist, into()]""")
    assert first[0] == "sector" and second == first
    sky.move(5, 5)
    assert sky.run(f"step(0); while (goal.dist < .4) zoom(1.13); {SETTLE} zoom(.9); return following.kind") == "sun"


def test_stepping_to_a_day_without_the_followed_company_shows_the_whole_day(sky):
    dist, kind = sky.run(f"""visitDay(1001); {SETTLE}
        const next = new Set(readDay(1002).crowd.who), gone = crowd.slots.find(c => !next.has(c.id));
        goTo({{kind: 'company', id: gone.id}}); {SETTLE}
        stepDay(1); {SETTLE}
        return [camera.dist / FULL_VIEW, following.kind]""")
    assert dist == pytest.approx(1, abs=1e-3) and kind == "sun"


def test_holding_an_arrow_key_keeps_up_with_the_days(sky):
    most, missing, extra, day = sky.run(f"""visitDay(700); {SETTLE} let most = 0;
        for (let i = 0; i < 200; i++) {{
          stepDay(1); for (let k = 0; k < 8; k++) step(.018);
          most = Math.max(most, crowd.slots.length);
        }}
        {SETTLE}
        const who = [...readDay(pick).crowd.who];
        return [most, who.filter(id => !crowd.of.has(id)).length, crowd.slots.length - who.length, pick]""")
    assert [missing, extra, day] == [0, 0, 900] and most <= CROWD


def test_no_number_is_shown_before_its_day_has_come_in(sky):
    early, late = sky.run(f"""visitDay(1001); for (let i = 0; i < 30; i++) step(.05);
        const early = [$('place').textContent, ...describe({{kind: 'sector', id: 2}})]; {SETTLE}
        return [early, describe({{kind: 'sector', id: 2}})]""")
    assert "%" not in "".join(early)
    assert "%" in late[0] or "did not move" in late[0]


def test_a_day_left_out_says_so(sky):
    said, near, pick = sky.run(f"""flyTo('{LEFT_OUT}');
        return [aboutDate('{LEFT_OUT}'), $('ask').textContent, DAYS[pick][0]]""")
    assert "left out, because a sector is missing" in said and "is left out, because" in near
    assert pick in ("2014-04-15", "2014-04-17")


def test_the_view_cannot_back_far_off_or_swing_far_round(sky):
    limit, centred, yaw, pitch = sky.run("""zoom(.3); goal.target = [1, .5, .5]; for (let i = 0; i < 30; i++) zoom(1.3);
        const centred = Math.hypot(...goal.target.map((v, j) => v - HOME.target[j]));
        for (let i = 0; i < 200; i++) turn(.1, .1);
        return [goal.dist / HOME.dist, centred, goal.yaw - HOME.yaw, goal.pitch - HOME.pitch]""")
    assert limit < 1.1 and centred < 0.01
    assert 0.3 < yaw <= 0.55 and 0.15 < pitch <= 0.32


def test_scrolling_out_leaves_a_day_in_every_period(sky):
    left = sky.run("""return PERIODS.map(p => {
        visit(p); visitDay(p.first);
        for (let i = 0; i < 40; i++) { zoom(1.2); step(.05); }
        for (let i = 0; i < 60; i++) step(.05);
        return pick; })""")
    assert set(left) == {-1}


def test_a_hovered_star_slows_and_resumes_without_a_jump(sky):
    look(sky, CAMERAS[0], 0)
    moves = sky.run("""const at = () => [live[1800], live[1801]];
        const travel = frames => { let far = 0, biggest = 0, was = at();
            for (let i = 0; i < frames; i++) { step(1 / 60);
                const now = at(), d = Math.hypot(now[0] - was[0], now[1] - was[1]);
                far += d; biggest = Math.max(biggest, d); was = now; }
            return [far, biggest]; };
        updateHover = () => {};
        const free = travel(120); hover = 600; travel(60); const slowed = travel(120);
        hover = -1; const release = travel(240), after = travel(120);
        return [free[0], slowed[0], release[1] / free[1], after[0], held.size]""")
    free, slowed, jump, after, holding = moves
    assert slowed < 0.25 * free and after > 0.5 * free
    assert jump < 3 and holding == 0


def test_arrows_step_one_day_and_cross_period_edges(sky):
    sky.run("visit(PERIODS.find(p => p.name === '2013 slide'))")
    end = sky.run("return last")
    sky.key("\ue012")  # left arrow from the period: its newest day
    assert sky.run("return pick") == end
    sky.run("stepped = 0")
    sky.key("\ue014")  # right arrow, past the edge of the period
    assert sky.run("return [pick, first, last]") == [end + 1, 0, DAYS - 1]


@pytest.mark.parametrize("text,date", [
    ("23 March 2020", "2020-03-23"), ("23/3/2020", "2020-03-23"), ("23-03-20", "2020-03-23"),
    ("2020-03-23", "2020-03-23"), ("mar 2020", "2020-03-01"), ("2020", "2020-01-01"),
    ("March 2020", "2020-03-01"), ("25th March 2021", "2021-03-25"), ("March 25th, 2021", "2021-03-25"),
    ("3rd of feb 2020", "2020-02-03"), ("23 March", None), ("31/2/2020", None), ("3/23/2020", None),
    ("banana 2020", None), ("12", None),
])
def test_dates_are_read_day_first(sky, text, date):
    assert sky.run(f"const read = readDate({json.dumps(text)}); return read && read.date") == date


def test_a_typed_date_flies_there_or_says_why_not(sky):
    for key in "7/3/2014\ue007":
        sky.key(key)
    assert sky.run("return [DAYS[pick][0], $('ask').textContent]") == ["2014-03-07", "Fri 7 Mar 2014"]
    near = sky.run("flyTo('8/3/2014'); return [DAYS[pick][0], $('ask').textContent]")
    assert near[0] == "2014-03-07" and near[1].startswith("8 Mar 2014 was a Saturday, no trading recorded")
    stayed = sky.run("flyTo('1990'); return [DAYS[pick][0], $('ask-hint').textContent]")
    assert stayed[0] == "2014-03-07" and stayed[1].startswith("the record runs from")


def click_on(sky, selector):
    x, y = sky.run(f"""const b = document.querySelector({json.dumps(selector)}).getBoundingClientRect();
        return [b.x + b.width / 2, b.y + b.height / 2]""")
    sky.click(x, y)


def test_a_date_typed_after_clicking_a_button(sky):
    click_on(sky, "#periods button:last-child")
    for key in "7 March 2014\ue007":
        sky.key(key)
    assert sky.run("return [DAYS[pick][0], first]") == ["2014-03-07", 0]


def test_a_typed_month_opens_its_calendar(sky):
    sky.key("\ue008")  # a real Shift before the capital
    for key in "Feb 2014\ue007":
        sky.key(key)
    shown = sky.run("""return [finderOpen(), finderYear, $('finder').querySelector('.marked p').textContent,
        $('meter').classList.contains('open'), pick]""")
    assert shown == [True, 2014, "Feb", False, -1]
    click_on(sky, '#finder [data-date="2014-02-03"]')
    assert sky.run("return [DAYS[pick][0], finderOpen()]") == ["2014-02-03", False]


def test_the_calendar_lights_only_trading_days(sky):
    shown, traded, said = sky.run("""openFinder(2014);
        return [[...$('finder').querySelectorAll('.month button')].map(b => b.dataset.date),
            DAYS.map(d => d[0]).filter(d => d.startsWith('2014')), aboutDate('2014-03-07')]""")
    assert shown == traded and said.startswith("Fri 7 March 2014. The market ")


def test_one_scroll_goes_from_the_galaxy_into_a_day_and_back(sky):
    """No click on the way, and the sun never appears or vanishes in one frame."""
    look(sky, CAMERAS[0], 0)
    spot = sky.run("return starOnScreen(1000)")
    sky.move(spot["x"], spot["y"])
    result = sky.run("""step(0); let worst = 0, was = deepness();
        const run = (factor, ticks) => { for (let i = 0; i < ticks * 6; i++) {
            if (i % 6 === 0) zoom(factor);
            step(1 / 60);
            worst = Math.max(worst, Math.abs(deepness() - was)); was = deepness(); } };
        run(.88, 45); for (let i = 0; i < 120; i++) step(1 / 60);
        const inside = [pick >= 0, goal.dist, insideness()], day = pick;
        run(1.14, 50); for (let i = 0; i < 240; i++) step(1 / 60);
        const out = [pick, goal.dist / HOME.dist, Math.hypot(...goal.target.map((v, j) => v - HOME.target[j]))];
        return [inside, out, worst, day];""")
    inside, out, worst, day = result
    assert inside == [True, 0.055, 1]
    assert out[0] == -1 and out[1] > 1 and out[2] < 0.05
    assert worst < 0.08


def test_the_way_in_and_out_is_even(sky):
    """At a steady scroll everything on screen grows at a steady pace, through the opening of the day too."""
    ringed, spot = point_at_a_star(sky)
    paces = sky.run("""const run = (way, done) => { const list = []; let was = null;
            for (let i = 0; i < 2000 && !done(); i++) { if (i % 8 === 0) zoom(Math.exp(way * .12)); step(1 / 60);
              // How wide the sun or star's surroundings look: a fixed length beside it, measured on screen.
              const size = (pick >= 0 ? system.grow : .9) / project(...starAt(focused)).w;
              if (was && i > 60) list.push(Math.abs(Math.log(size / was)) * 60); was = size; }
            return list; };
        const into = run(-1, () => camera.dist < .32 || goal.dist <= .256);
        for (let i = 0; i < 200; i++) step(1 / 60);
        const out = run(1, () => camera.dist > 1.6);
        return [pick, into, out]""")
    for pace in paces[1:]:
        assert len(pace) > 25
        smoothed = np.convolve(pace, np.ones(12) / 12, "valid")
        assert smoothed.max() < 1.45 * np.median(smoothed) and smoothed.min() > .6 * np.median(smoothed)


def test_leaving_a_day_returns_to_where_we_were_without_a_jump(sky):
    result = sky.run("""visit(yearPeriod(2014)); for (let i = 0; i < 60; i++) step(.05);
        const was = [goal.dist, ...goal.target];
        visitDay(first + 5); for (let i = 0; i < 80; i++) step(.05);
        let worst = 0, before = deepness(); leaveDay();
        for (let i = 0; i < 200; i++) {
          step(1 / 60); worst = Math.max(worst, before - deepness()); before = deepness(); }
        return [pick, period.name, worst, Math.hypot(...[goal.dist, ...goal.target].map((v, j) => v - was[j]))]""")
    assert result[:2] == [-1, "2014"]
    assert result[2] < 0.08 and result[3] < 0.2


def click_year(sky, year):
    sky.run("for (let i = 0; i < 100; i++) step(.05)")
    x, y, light = sky.run(f"""const years = [...document.querySelectorAll('#marks .year')];
        const b = years.find(b => b.textContent === '{year}'), r = b.getBoundingClientRect();
        return [r.x + r.width / 2, r.y + r.height / 2, Number(b.style.opacity)]""")
    assert light > 0.5, f"{year} is not on the line"
    sky.click(x, y)
    return sky.run("return [period.name, finderOpen()]")


def test_the_line_of_years_opens_five_years_then_one(sky):
    assert click_year(sky, 2015) == ["2015–19", False]
    assert click_year(sky, 2016) == ["2016", False]
    assert click_year(sky, 2017) == ["2017", False]  # neighbours stay within reach
    shown = sky.run("""return [...document.querySelectorAll('#marks .year')].filter(b => Number(b.style.opacity) > .5)
        .map(b => b.textContent)""")
    assert shown == ["2015", "2016", "2017"]


def test_blocks_of_years_lead_to_each_other(sky):
    sky.run("visit(PERIODS.find(p => p.name === '2015–19')); for (let i = 0; i < 100; i++) step(.05)")
    click_on(sky, "#marks .block")
    assert sky.run("return period.name") == "2012–14"


def test_scrolling_enters_the_star_that_was_pointed_at(sky):
    for index in range(5):
        sky.run(f"visit(PERIODS[{index}]); for (let i = 0; i < 100; i++) step(.05)")
        spot = sky.run("return starOnScreen(first + Math.floor((last - first) / 2))")
        sky.move(spot["x"], spot["y"])
        pointed, entered = sky.run("""step(0); const pointed = hover;
            for (let i = 0; i < 180; i++) { if (i % 6 === 0) zoom(.9); step(1 / 60); }
            return [pointed, pick]""")
        assert pointed >= 0 and entered == pointed
        sky.move(5, 400)


def test_scrolling_opens_nothing_unless_a_star_is_pointed_at(sky):
    look(sky, CAMERAS[0], 0)
    spot = sky.run("""for (let x = 300; x < innerWidth - 300; x += 40)
        if (nearestStar(x, innerHeight - 140, 0, N - 1, 60) < 0) return {x, y: innerHeight - 140};""")
    sky.move(spot["x"], spot["y"])
    opened = sky.run("""step(0); for (let i = 0; i < 180; i++) { if (i % 6 === 0) zoom(.88); step(1 / 60); }
        return [pick, goal.dist]""")
    assert opened == [-1, 0.6]


def test_a_sun_opens_late_and_only_for_the_ringed_star(sky):
    look(sky, CAMERAS[0], 0)
    spot = sky.run("return starOnScreen(1000)")
    sky.move(spot["x"], spot["y"])
    ringed, opened, at = sky.run("""step(0); const ringed = hover;
        for (let i = 0; i < 600 && pick < 0; i++) { if (i % 6 === 0) zoom(.9); if (pick < 0) step(1 / 60); }
        return [ringed, pick, camera.dist]""")
    assert ringed >= 0 and opened == ringed and at < .93
    assert sky.run("return [focused, focus > .8]") == [opened, True]


WHEEL = """const wheel = d => canvas.dispatchEvent(new WheelEvent('wheel', {deltaY: d, cancelable: true}));
    const frames = n => { for (let i = 0; i < n; i++) step(1 / 60); };
"""


def point_at_a_star(sky, i=1000):
    look(sky, CAMERAS[0], 0)
    spot = sky.run(f"return starOnScreen({i})")
    sky.move(5, 5)          # the mouse may be resting there already, and would not report it
    sky.move(spot["x"], spot["y"])
    return sky.run("step(1 / 60); return hover"), spot


def test_a_flick_of_the_wheel_opens_only_once_the_star_is_seen_up_close(sky):
    ringed, spot = point_at_a_star(sky)
    result = sky.run(WHEEL + """for (let i = 0; i < 20; i++) wheel(-110);
        const early = pick;
        let off = 0, n = 0;
        while (pick < 0 && n++ < 200) { step(1 / 60); const s = starOnScreen(aimed ? aimed.day : pick);
          if (pick < 0) off = Math.max(off, Math.hypot(s.x - pointer.x, s.y - pointer.y)); }
        return [early, pick, off, camera.dist, focus]""")
    early, opened, off, dist, faded = result
    assert early == -1 and opened == ringed
    assert off < 4 and dist < .93 and faded > .9


def test_one_tick_on_a_star_is_not_enough_even_close_up(sky):
    look(sky, CAMERAS[0], 0)
    sky.run(WHEEL + """retarget(() => { goal.dist = .7; goal.target = [0, 1, 2].map(k => live[3000 + k]); });
        frames(150)""")
    spot = sky.run("return starOnScreen(1000)")
    sky.move(spot["x"], spot["y"])
    one = sky.run(WHEEL + "step(0); wheel(-110); frames(90); return [hover >= 0, pick]")
    assert one == [True, -1]
    assert sky.run(WHEEL + "for (let i = 0; i < 4; i++) wheel(-110); frames(90); return pick === aimed.day")


def test_out_and_in_again_returns_to_the_same_day(sky):
    ringed, spot = point_at_a_star(sky)
    result = sky.run(WHEEL + """const into = () => {
          for (let n = 0; n < 900 && !visiting(); n++) { if (n % 4 === 0) wheel(-110); step(1 / 60); }
          return pick; };
        const opened = into(); frames(90);
        while (goal.dist < 2) { wheel(110); frames(4); }
        frames(90);
        return [opened, pick, into()]""")
    assert result == [ringed, -1, ringed]


def test_a_shaky_hand_that_then_rests_keeps_its_day(sky):
    ringed, spot = point_at_a_star(sky)
    into = WHEEL + """for (let n = 0; n < 900 && !visiting(); n++) { if (n % 4 === 0) wheel(-110); step(1 / 60); }
        return pick;"""
    for dx in (-5, 5):                      # ten pixels of shake between ticks
        sky.move(spot["x"] + dx, spot["y"])
        sky.run(WHEEL + "wheel(-110); frames(4)")
    assert sky.run(into) == ringed
    sky.run(WHEEL + "frames(90); while (goal.dist < 2) { wheel(110); frames(4); } frames(90)")
    sky.move(spot["x"] + 4, spot["y"])      # a small twitch after resting
    assert sky.run(into) == ringed


def test_moving_away_lets_the_star_go_without_a_jump(sky):
    ringed, spot = point_at_a_star(sky)
    sky.run(WHEEL + "for (let i = 0; i < 6; i++) wheel(-110); frames(12)")
    before = sky.run("return [...camera.target]")
    sky.move(spot["x"] + 200, spot["y"] + 100)
    after = sky.run("step(1 / 600); return [aimed === null, ...camera.target]")
    assert after[0] and max(abs(a - b) for a, b in zip(before, after[1:])) < .01


def test_typing_in_the_calendar_shows_there(sky):
    sky.run("openFinder(2014)")
    sky.key("5")
    about, hint = sky.run("return ['.about', '.hint'].map(c => document.querySelector('#finder ' + c).textContent)")
    assert about == "5" and hint.startswith("a date, such as")
    assert sky.run("return [finderOpen(), $('ask').classList.contains('open')]") == [True, False]
    sky.run("hush()")
    assert sky.run("return document.querySelector('#finder .about').textContent") == "Pick a day, or type a date"


def test_words_stay_with_what_was_chosen_while_the_pointer_rests(sky):
    sky.run(f"visitDay(1001); {SETTLE}")
    for k in range(3):
        spot = sky.run(f"const p = planets[{k * 3}]; return projectInside(p.x, p.y, p.z)")
        sky.move(spot["x"], spot["y"])
        kinds = sky.run("""const seen = new Set();
            for (let i = 0; i < 1200; i++) { step(.05); seen.add(pointed.kind + pointed.id); }
            return [...seen]""")
        assert len(kinds) == 1 and kinds[0].startswith("sector")
    # And after a click, whatever the way there brings under the pointer.
    kinds = sky.run("""goTo({kind: 'sector', id: 1}); const seen = new Set();
        for (let i = 0; i < 400; i++) { step(.05); seen.add(pointed.kind + pointed.id); } return [...seen]""")
    assert kinds == ["sector1"]


def test_no_passing_star_is_named_on_the_way_to_a_day(sky):
    spot = sky.run("for (let i = 0; i < 90; i++) step(.05); return starOnScreen(500)")
    sky.move(spot["x"], spot["y"])
    named = sky.run("""step(0); visitDay(500); let named = 0;
        for (let i = 0; i < 200; i++) { step(1 / 60); named += hover >= 0; } return [named, pick]""")
    assert named == [0, 500]


def test_a_shown_name_never_changes_sides(sky):
    jumps = sky.run(f"""visitDay(1001); {SETTLE} goTo({{kind: 'sector', id: 2}}); pointer.over = false;
        const was = new Map(); let jumps = 0;
        for (let i = 0; i < 1200; i++) {{
          step(.05);
          for (const [key, label] of labelled) {{
            if (was.get(key)?.label === label && was.get(key).left !== label.left) jumps++;
          }}
          was.clear(); for (const [key, label] of labelled) was.set(key, {{label, left: label.left}});
        }}
        return jumps""")
    assert jumps == 0


def test_the_guide_tells_a_figure_never_published_from_one_that_came_later(sky):
    said = sky.run(f"""visitDay(1001); {SETTLE} const date = DAYS[1001][0], was = system.day_.slow;
        const out = published => ({{list: [{{published}}]}});
        const set = (inflation, growth) => {{
          system.day_.slow = {{inflation: out(inflation), growth: out(growth)}};
          return slowWords(date); }};
        const said = [set('', '9999-01-01'), set('1999-01-01', '9999-01-01'), set('1999-01-01', '1999-01-01')];
        system.day_.slow = was;
        return said""")
    assert "No inflation rate was published" in said[0] and "economic growth figure was not known that day" in said[0]
    assert "inflation figure was already out" in said[1] and "economic growth figure was not known" in said[1]
    assert "figures were already out" in said[2] and "not known" not in said[2]


def test_escape_puts_the_guide_away_first(sky):
    sky.run(f"visitDay(1001); {SETTLE} $('guide-toggle').click()")
    sky.key("\ue00c")
    assert sky.run("return [$('guide').classList.contains('open'), visiting()]") == [False, True]
    sky.key("\ue00c")
    assert sky.run("return visiting()") is False


def test_replay_inside_a_day_stops_without_a_jump(sky):
    leap = sky.run(f"""visitDay(1001); {SETTLE} let most = 0;
        for (const wait of [12, 60, 110]) {{
          $('replay').click(); let was = system.head;
          for (let i = 0; i < 500; i++) {{
            if (i === wait) $('replay').click();
            step(1 / 60);
            most = Math.max(most, Math.abs(system.head - was)); was = system.head;
          }}
          if (!arrived() || system.again >= 0) return 99;
        }}
        return most""")
    assert leap < .08


def test_the_guide_follows_where_you_are(sky):
    say = lambda setup: sky.run(setup + "; for (let i = 0; i < 80; i++) step(.05); return $('guide').textContent")
    assert "Each star is one trading day" in say("$('guide-toggle').click()")
    inside = say("visitDay(1001)")
    assert sky.run("return longDate(DAYS[1001][0])") in inside and f"{CROWD} companies" in inside
    assert "Finding a day" in say("goHome(); openFinder(2014)")
    assert "The slide of 2013" in say("closeFinder(); visit(PERIODS[1])")


def test_home_waits_a_minute_and_periods_stay(sky):
    drift = """goHome(); goal.yaw = 2; for (let i = 0; i < 40; i++) step(.05); idle = 0;
        return [55, 6].map(wait => { for (let i = 0; i < wait * 20; i++) step(.05); return goal.yaw; })"""
    assert sky.run(drift) == [2, 0.34]
    assert sky.run("""visit(PERIODS.find(p => p.first > 0 && p.last > p.first)); goal.yaw = 2;
        for (let i = 0; i < 70 * 20; i++) step(.05); return goal.yaw""") == 2


def test_a_moving_mouse_is_not_idle(sky):
    sky.run("goHome(); goal.yaw = 2; for (let i = 0; i < 40; i++) step(.05)")
    for x in (500, 510, 520):
        sky.move(x, 600)
        sky.run("for (let i = 0; i < 40 * 20; i++) step(.05)")
    assert sky.run("return [goal.yaw, drifting]") == [2, False]


@pytest.mark.parametrize("touch", ["move", "click", "scroll"])
def test_interrupting_the_drift_home_stops_it_there(sky, touch):
    sky.move(400, 600)
    before = sky.run("""goHome(); goal.yaw = 2; for (let i = 0; i < 63 * 20; i++) step(.05);
        return [camera.yaw, drifting]""")
    assert 0.5 < before[0] < 1.95 and before[1]
    if touch == "move":
        sky.move(410, 610)
    elif touch == "click":
        sky.click(400, 600)
    else:
        sky.run("canvas.dispatchEvent(new WheelEvent('wheel', {deltaY: 10, cancelable: true}))")
    after = sky.run("for (let i = 0; i < 60; i++) step(.05); return [camera.yaw, drifting]")
    assert after[0] == pytest.approx(before[0], abs=0.01) and not after[1]


def test_a_page_with_nothing_inside_its_days_says_so(browser, tmp_path):
    path = tmp_path / "bare.html"
    path.write_text(page.assemble(synthetic()[0], day_systems.NOTHING), encoding="utf-8")
    browser.open(path.as_uri())
    shown = browser.run(FREEZE + """visitDay(5); for (let i = 0; i < 80; i++) step(.05); zoom(.01);
        for (let i = 0; i < 80; i++) step(.05); draw();
        return [$('line').textContent, deepness(), insideness(), goal.dist, gl.getError()]""")
    assert "still being downloaded" in shown[0] and shown[1:] == [1, 0, 0.3, 0]
    assert browser.errors() == []


def test_gas_is_drawn_smaller_until_frames_keep_the_screen_s_beat(sky):
    steps = sky.run("""softStep = 1;
        const feed = list => { for (let i = 0; i < 180; i++) measure(list[i % list.length], 1); return softStep; };
        return [feed([13.3, 13.4]), feed([13.3, 13.3, 26.7]), feed([13.3, 13.4])]""")
    assert steps == [1, 2, 2]


def test_page_runs_without_errors_or_network(browser):
    browser.open(browser.url)
    browser.key("`")
    seen = browser.run("""await new Promise(r => setTimeout(r, 2600));
        for (const button of $('periods').children) { button.click(); step(.05); draw(); }
        visitDay(1001); for (let i = 0; i < 60; i++) step(.05); draw();
        $('replay').click(); step(.05); draw();
        stepDay(1); step(.05); draw();
        goTo({kind: 'company', id: crowd.slots[0].id}); for (let i = 0; i < 60; i++) step(.05); draw();
        goHome(); for (let i = 0; i < 80; i++) step(.05); $('replay').click(); step(1); draw();
        return [gl.getError(), building, $('meter').classList.contains('open')]""")
    assert seen == [0, True, True]
    assert browser.errors() == []
    assert [u for u in browser.requests() if not u.startswith(("file:", "data:"))] == []


def test_only_stretches_on_record_are_offered(sky):
    names, marks, years = sky.run("return [PERIODS.map(p => p.name), MARKS.length, YEARS.map(y => y.year)]")
    assert names == ["All time", "2013 slide", "2012–14", "2015–19", "Last year"]
    assert marks == 0 and years == [2012, 2013, 2014, 2015, 2016, 2017]


def test_builder_leaves_nothing_to_load_and_escapes_data():
    html = page.assemble([["2020-01-01", -4.5, 0.0, 0.0]], {"companies": ["</script>"]}, "QUJD")
    assert " src=" not in html and 'rel="stylesheet"' not in html
    assert "http" not in html.replace("http://www.w3.org", "")
    data = html.split('id="data">')[1].split("</script>")[0]
    assert json.loads(data)["systems"] == {"companies": ["</script>"]}
    assert 'id="crowd">QUJD</script>' in html
