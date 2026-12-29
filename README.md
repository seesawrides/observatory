# Observatory

**India's stock market since April 2012, drawn as a galaxy you can fly through. Every star is one trading day, and every star opens into a solar system.**

[![A dark sky with a long cloud of stars, red on the left, amber in the middle, and a thin blue-white arm on the right that ends at March 2020](pictures/galaxy.jpg)](pictures/galaxy.jpg)

*Every trading day from 2 April 2012 to 28 December 2026, as the page draws them. Click any picture here to see it in 4K.*

More than 3,600 trading days hang in the dark. Calm days burn red and amber. Violent ones burn blue-white and drift off to the right. The long falls sink below everything else. Scroll into any star and that day opens around you: the market is its sun, nine sectors are its planets, about five hundred companies circle with them, and the rupee, interest rates, inflation and economic growth move at the edge.

Every star, planet and ring stands where a real number put it. The rest, such as the glow, the drift and the dust, is there to make it feel alive. This document says which is which.

It runs on your own computer from one click, one command or one message to an AI agent. The program fetches the data itself, and brings it up to date each time you start it.

> Observatory is an art project. It is not financial advice, it predicts nothing, and it is not affiliated with or endorsed by the National Stock Exchange of India or any other source of its data.

## Contents

1. [What it is](#1-what-it-is)
2. [Why it exists](#2-why-it-exists)
3. [Run it](#3-run-it)
4. [Use it](#4-use-it)
5. [How to read the galaxy](#5-how-to-read-the-galaxy)
6. [How to read a day](#6-how-to-read-a-day)
7. [What is data and what is only for looks](#7-what-is-data-and-what-is-only-for-looks)
8. [Where the data comes from, and its terms](#8-where-the-data-comes-from-and-its-terms)
9. [Method](#9-method)
10. [Known gaps and limits](#10-known-gaps-and-limits)
11. [What was tested statistically](#11-what-was-tested-statistically)
12. [How the code is organised](#12-how-the-code-is-organised)
13. [Tests](#13-tests)
14. [Upkeep](#14-upkeep)
15. [Feedback and help](#15-feedback-and-help)
16. [How it was made](#16-how-it-was-made)
17. [Credits and licence](#17-credits-and-licence)

## 1. What it is

Observatory is a small Python program that builds one web page, `observatory.html`. The page has two levels.

- **The galaxy.** One star for each trading day from 2 April 2012. Its place shows how violent the market was, how far it stood below its highest close, and when it was.
- **The day.** Any star opens into a solar system that shows what happened inside that day: the market, fear, nine sectors, about 500 companies, a year of the rupee and of the Reserve Bank of India's interest rate, and a year of inflation and economic growth.

You move between the two with one continuous zoom. The page is a single file. Once it is built it makes no network requests, so it also opens without a connection.

In numbers, on 28 December 2026:

| | |
|---|---|
| Days shown | 3,644, from 2 April 2012 to 28 December 2026 |
| Trading sessions left out for lack of data | 7 ([listed below](#10-known-gaps-and-limits)) |
| Companies on a typical day | 499 |
| Different companies over the whole record | 1,663 |
| Size of the finished page | 13 MB |

## 2. Why it exists

A market chart turns years of fear and calm into one line. It is useful, and it is easy to forget.

Observatory tries to turn the same years into a place. A crash becomes somewhere you can go. You can stand inside 23 March 2020, see everything pulled in towards the sun, then step to the next morning and watch it move.

It is an art piece first. It is meant to be looked at, to make people curious, and to make some of them want to build something of their own. That purpose explains many choices below: few words on the screen, constant movement, and no buttons that a visitor has to learn. The data is held to a stricter rule than the art. Where a day was not recorded in full it is left out, and nothing is made up to fill it.

## 3. Run it

### What you need

- **Python 3.12 or newer**, from [python.org](https://www.python.org/downloads/).
- **git**, from [git-scm.com](https://git-scm.com/downloads). The program uses it to download the share prices, so it is needed even if you got this project as a zip file.
- **A browser with WebGL 2.** Current versions of Firefox, Chrome, Edge and Safari have it.
- **About 2 GB of free disk space**, and a connection for the first run.

Everything else installs itself inside the project's folder.

**Before you run it, know what it downloads.** The data is not in this repository. The program fetches it from public sources to your computer. Yahoo's terms forbid automated access, and the copies of the exchange's price files on GitHub carry no licence, so nobody has given permission for either. By running the program you make that choice for yourself. [Section 8](#8-where-the-data-comes-from-and-its-terms) lists every source with its terms.

### First, get the folder

Use **Code**, then **Download ZIP** at the top of this page, and extract the zip before you open anything in it. Or clone it with git:

```bash
git clone https://github.com/seesawrides/observatory observatory
```

Then choose any of the three ways. They all start the same program.

### Way 1: click

| System | Open this file | If the system hesitates |
|---|---|---|
| Linux | `start-linux.sh` | Right-click it and choose "Run as a Program". On some desktops a double-click only shows its text. |
| Mac | `start-mac.command` | The first time, macOS may refuse a downloaded file. Allow it under System Settings, Privacy & Security. |
| Windows | `start-windows.bat` | If "Windows protected your PC" appears, choose "More info", then "Run anyway". |

If Python or git is missing, the window says so, tells you where to get it, and stays open until you have read it.

### Way 2: one command

In the project's folder:

```bash
python3 run_observatory.py
```

On Windows:

```bash
py run_observatory.py
```

### Way 3: ask an AI agent

Paste this into any coding agent that can run commands on your computer:

```text
Get the Observatory from https://github.com/seesawrides/observatory and run it for me.
1. Clone it into a new folder called observatory.
2. In that folder, run: python3 run_observatory.py (on Windows: py run_observatory.py).
   It needs Python 3.12 or newer, and git. If one is missing, tell me how to get it
   and ask me before installing anything.
3. The first run sets itself up, downloads about 360 MB and takes 5 to 15 minutes.
   It opens the page, observatory.html in that folder, in my browser early on.
   Leave it running until it says "The stocks are in", then tell me to reload the page.
4. If it stops early, run the same command again; it carries on where it was.
   If it still fails, show me its last lines.
To open it again later, or to bring it up to date, run the same command.
```

### What happens on the first run

1. The program makes a private Python environment, `.venv`, inside the folder and installs four packages into it, with the ones they depend on.
2. It downloads the market index. After about 15 seconds the galaxy opens in your browser, and you can already fly around it.
3. It downloads everything that lies inside the days. When it says **"The stocks are in"**, reload the page, and every star can be opened.

On the laptop it was built on, the whole first run took 5 minutes 20 seconds. It downloaded about 360 MB, and used 1.6 GB for data and 235 MB for packages. If it is interrupted, start it again and it carries on.

### Every run after that

Start it the same way. The program asks only the sources that are out of date, rebuilds the page and opens it. That takes about a minute at most, and about two seconds if you ran it a short while ago.

The update happens when you start the program. Nothing runs in the background in between, and a page that is already open does not change until you reload it. To look without updating, double-click `observatory.html`.

A new trading day appears once every source has published it. The exchange closes at 15:30 in India and the program counts a session as finished from 16:00, but the companies' prices usually come later than the index. Until they arrive, the newest day waits in the Finder, greyed out, with the reason.

### Options

| Option | What it does |
|---|---|
| `--offline` | Builds the page from the data you already have, without asking any source. |
| `--refetch` | Asks every source now, and downloads the whole history of the index again. |
| `--no-browser` | Builds the page without opening it, and prints where it is. |

They work with the start files too, for example `./start-linux.sh --offline` in a terminal.

### If something goes wrong

| What you see | What to do |
|---|---|
| It needs Python 3.12 or newer | Install it from [python.org](https://www.python.org/downloads/) and start again. |
| It needs git | Install it from [git-scm.com](https://git-scm.com/downloads) and start again. |
| Python could not create its environment | On Debian or Ubuntu, run `sudo apt install python3-venv` and start again. |
| A source failed | The page is still built, with the copy you already have. Start it again later. |
| The first run stopped halfway | Start it again. It carries on where it was. |
| "This page needs WebGL 2" | Use a current browser, and check that hardware acceleration is switched on in its settings. |
| The page feels slow | Close other heavy tabs. Press the `` ` `` key to see the frame rate and which graphics chip is used. |

### Remove it

Delete the folder. The page, the data and the packages are all inside it. Two shared caches can stay behind in your user account: the one Python's installer keeps for every project, and a very small one from the `yfinance` package.

### What has been tried

This list is exact, so that you know what to expect.

- **Tried in full, from an empty copy:** Fedora Linux 45 with Python 3.15, with the command, with `start-linux.sh` started from a terminal, and with the prompt for an agent. Also what it says when Python is missing or too old, when git is missing, and when there is no connection.
- **Also tried on Fedora:** starting `start-linux.sh` with a click, through "Run as a Program".
- **Browsers:** Firefox and Chromium's engine, on Linux.
- **Not tried yet:** Windows, macOS, other kinds of Linux, Safari, and touch screens. The start files for Windows and Mac are written and the packages exist for both, on Python 3.12 to 3.15, but nobody has run them there. If you do, please [say how it went](#15-feedback-and-help).

## 4. Use it

There is nothing to learn first. Point at a star until a ring appears around it, then scroll, and you fall into that day.

### In the galaxy

| Do this | And this happens |
|---|---|
| Scroll | You move closer or further away. If a star is ringed, you go into it. |
| Click a star | You fly into it. |
| Drag | You look around. |
| **2013 slide**, **2020 crash**, **Last year** | Only those days stay lit, and the view goes to them. |
| The line of years | Shows a block of years, and then a single year. |
| **Home** | Brings back the whole galaxy. |
| **Finder** | Opens a calendar of every trading day, each in its star's colour. |
| **Replay** | Plays the record from the first day to the last, in a little under a minute. Press again to stop. |
| **Guide** | Explains whatever you are looking at. |

### Inside a day

| Do this | And this happens |
|---|---|
| Point at anything | It lights up and says in one or two sentences what it did. |
| Scroll towards it, or click it | You go up to it. Near the companies, their names appear. |
| **Previous**, **Next** | You travel to the trading day before or after. |
| **Replay** | Plays the falling-in of this day again. |
| **Back**, or scroll out | You return to the galaxy. |

### With the keyboard

| Key | What it does |
|---|---|
| Any letter or number | Starts typing a date. No box has to be opened first. |
| `Enter` | Flies to the date you typed. A month or a year opens its calendar. |
| `←` `→` | The trading day before or after. |
| `Esc` | One step back: closes the Finder or the Guide, leaves the day, then goes home. |
| `` ` `` | Shows or hides the frame rate. |

Dates can be written the way people write them: `23 march 2020`, `23/3/2020`, `2020-03-23`, `25th of March 2021`, `march 2020` or `2020`. The day comes before the month. If the market was closed that day, the page says so and offers the nearest day it has.

If your system is set to reduce motion, the page keeps still where it can. If you leave it alone for a minute while the whole galaxy is showing, the view slowly drifts home.

## 5. How to read the galaxy

| On the screen | What it means |
|---|---|
| One star | One trading day |
| Further right | The market was more violent |
| Lower | The market was further below its highest close so far |
| Nearer to you | More recent |
| Red and amber | Calm |
| White and blue-white | Violent |

**Colour never means up or down.** The biggest fall and the biggest rise of the record came fifteen days apart, in March and April 2020, and both burn blue-white. As with real stars, red is the cooler end and blue-white the hotter.

A star's colour and its place from left to right say the same thing: how much the market had been swinging *up to and including that day*, with recent days counting most. A quiet day in the middle of a crash is therefore still blue-white. The size of that one day's own move is shown inside the day.

**What to look for**

- **The dense red and amber bank on the left** is ordinary life. Most days are here.
- **The arm that reaches right and down** is the crash of 2020. Press **2020 crash** to light up its days from February to June. The market became violent in about five weeks and needed about five months to calm down.
- **The low stretch at the far end** is the market of 2012 and 2013. The galaxy opens in 2012, but depth is measured from the highest close since 2005, so those days still lie below the peak of January 2008.
- **The slope of the whole cloud.** Violent days tend to lie low. [Section 11](#11-what-was-tested-statistically) says how far that can be trusted.

## 6. How to read a day

| A calm day: 24 December 2025 | A violent day: 23 March 2020 |
|---|---|
| [![An amber sun with short rays. Nine planets and hundreds of small worlds circle it far out, on almost level paths](pictures/calm-day.jpg)](pictures/calm-day.jpg) | [![A blue-white sun with long rays. Nine planets and hundreds of small worlds are drawn in close, and their paths fall steeply](pictures/23-march-2020.jpg)](pictures/23-march-2020.jpg) |
| The market fell 0.2%, and 187 of 495 companies rose. | The market fell 12.8%, and 3 of 497 companies rose. |

| On the screen | What it is | How to read it |
|---|---|---|
| The sun | The NIFTY 500, an index of 500 companies that stands here for the whole market | Its height is the market's move that day. Its colour is the colour of the star you came from. |
| The sun's rays | India VIX, an index of the swings that option prices expect | Longer rays mean more fear. |
| Nine planets | Bank, PSU Bank, Auto, Metal, Realty, Energy, IT, FMCG and Pharma | See height, distance and colour below. The stream behind each is its last 23 trading days. |
| Threads between planets | Sectors that had been moving alike | Many threads mean the sectors were moving as one. |
| About 500 small worlds | The most traded companies of that time | The same height, distance and colour as the planets. |
| The ribbon ring | The rupee against the US dollar, over 250 trading days | It sinks as the rupee weakens. |
| The other ring | The Reserve Bank of India's policy rate, over 250 trading days | A step up is a rise in the rate, a step down is a cut. |
| Two far worlds with hoops | Inflation, and economic growth | Height is the change over a year. Behind inflation lie 12 dashes, one for each month. Behind growth lie 4, one for each quarter. |

(PSU banks are owned by the government. FMCG is fast-moving consumer goods, such as food and soap.)

For planets and companies, three things carry the numbers:

- **Height** is how far it moved since the close before. Above the middle rose, below it fell.
- **Distance from the sun** is how loosely it had been moving with the market over the last 60 sessions. In a crash almost everything is sold together, so almost everything is pulled in. That is why a panic looks crowded and an ordinary day looks wide and scattered. On 23 March 2020, the worst fall of the record, the companies stood closer to the sun than on any other day.
- **Colour** is the size of that day's own move, from red to blue-white, whether it rose or fell.

The scales are the same on every day, so two days can be compared by eye.

### A worked example, with made-up numbers

Suppose that on some day the market fell 0.5%, a sector rose 1.2%, and one company fell 4%. Over the last 60 sessions the sector had a correlation of 0.90 with the market, and the company 0.30.

- The sun sits slightly below the middle.
- The sector is a red-amber planet a little above the middle. Its distance is 0.5 + 2 × √(2 × (1 − 0.90)) = **1.39**, so it circles close in.
- The company is a paler world well below the middle. Its distance is 0.5 + 2 × √(2 × (1 − 0.30)) = **2.87**, so it circles about twice as far out.

In one look: the market slipped, this sector went its own way that day although it usually follows, and this company fell hard and rarely follows anyone.

### Inflation and growth are slower than the rest

Prices and growth are measured by the month and the quarter, so the page never draws them as if they changed daily. The two far worlds show the figure *for* the month or quarter the day lies in, or the newest one there is. That figure was usually published weeks later, so people on that day did not know it yet. When you point at one, the page says whether it was already out.

## 7. What is data and what is only for looks

Everything that makes a claim is data. The rest is there to make it feel alive.

| Data | Only for looks |
|---|---|
| A star's place across, down and in depth | A small random scatter, so that stars do not sit on top of each other, and a slow drift |
| A star's colour | Its twinkle and glow |
| Where the coloured gas gathers, which follows the days | The gas's texture and its movement |
| The thread, which joins the days in order | The 2,600 faint specks of distant dust |
| The height, distance and colour of planets and companies | Their size, their position around the circle, and their speed. Speed follows from distance alone, as in a real solar system |
| The last point of each sector's stream | The curve before it, which is softened for the eye |
| The heights of the two rings | How fast they turn. The rupee's ring is softened too |
| The height of the two far worlds, and the number of dashes behind them | Their hoops and their slow sway |
| The length of the sun's rays | Their flicker |

Three details for careful readers:

- A company's distance has a tiny random shift added, about a hundredth of the scale, so that companies with equal values can be told apart.
- Where a stream or a ring has a gap in its history, the drawn line bridges it. The numbers in the text are never bridged.
- The rings and far worlds are drawn taller than planets are, because their changes are slower and smaller. Compare a ring with itself, and never with a planet.

## 8. Where the data comes from, and its terms

**No market data files are in this repository**, and neither is the finished page, because the page contains the data. The only things here that were made from the data are three pictures of the page and the few figures quoted in this document. Each person who runs the program downloads their own copy. Please do not publish `observatory.html` or the `data` folder. The right to share what is in them belongs to the sources.

This project is not affiliated with, endorsed by or approved by any of these sources. The terms were read in December 2026. This is a plain reading of them, not legal advice, and they can change.

| What | Source | Terms, in short |
|---|---|---|
| NIFTY 500, India VIX and the nine sector indices | Yahoo Finance, through the [yfinance](https://github.com/ranaroussi/yfinance) package | [Yahoo's terms](https://legal.yahoo.com/xw/en/yahoo/terms/otos/index.html) **forbid automated access.** |
| Daily prices of every company on the National Stock Exchange (NSE) | [tilak999/NSE-Data-bank](https://github.com/tilak999/NSE-Data-bank), a copy of NSE's daily files made by a third party | **No licence. Nobody has given permission to reuse it.** |
| Sessions, index closes and corporate actions missing from the two above | Three more third-party copies: [inquilabee/powernse](https://github.com/inquilabee/powernse), [anujbansalai/ansh0011](https://github.com/anujbansalai/ansh0011), [Harikrish0406/nse-equity-bhavcopy-archive](https://github.com/Harikrish0406/nse-equity-bhavcopy-archive) | **No licence. Nobody has given permission to reuse them.** |
| Rupees per US dollar | Board of Governors of the Federal Reserve System, [H.10 release](https://www.federalreserve.gov/releases/h10/) | [Public domain](https://www.federalreserve.gov/disclaimer.htm). The Board asks to be cited. |
| Rupees per US dollar, newest days | [European Central Bank](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) euro reference rates | [Free to use](https://www.ecb.europa.eu/services/using-our-site/disclaimer/) if the ECB is cited and any calculation is stated. The ECB publishes rupees and dollars per euro. **Rupees per dollar is this project's own calculation from those two.** |
| The Reserve Bank of India's policy rate | [Bank for International Settlements](https://data.bis.org/topics/CBPOL), central bank policy rates | [Free to use](https://data.bis.org/help/legal) if the BIS is cited, among other conditions. |
| Policy rate decisions newer than the BIS file | [Reserve Bank of India](https://www.rbi.org.in/) press releases, written down by hand | The date and rate only, each with its link, in [rbi_decisions.csv](observatory/by_hand/rbi_decisions.csv). |
| Consumer price inflation and real GDP growth | India's Ministry of Statistics and Programme Implementation (MoSPI), through the [server it offers for automated use](https://esankhyiki.mospi.gov.in/llms.txt) | It asks for the source, unit and period to be kept with the figures. No separate data licence was found. |
| Company names | Wikipedia: [companies listed on the NSE](https://en.wikipedia.org/wiki/List_of_companies_listed_on_the_National_Stock_Exchange_of_India) and [NIFTY 500](https://en.wikipedia.org/wiki/NIFTY_500) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Credit goes to Wikipedia's contributors. |

Using Yahoo and the copies of NSE's files is a choice this project makes with open eyes. The project has not found a free source of this history that gives permission. Whoever runs the program makes the same choice.

**How the program behaves towards these servers.** Its own downloader says plainly that it is a program, waits between requests to the same server, sends no personal information, and stops when a server refuses it. NSE's website is never contacted, because its terms forbid automated use. The Yahoo figures are fetched by the `yfinance` package instead, which has its own way of connecting and presents itself to Yahoo as a web browser.

**Considered and not used.** The index publisher's website was left out because its terms forbid automation. The Reserve Bank's database, the mutual fund and depository bodies, India's open data portal, FRED and the BSE were left out because their terms are silent or an account is needed. Valuations, bond yields, money supply, further sector indices and the buying and selling of foreign and domestic institutions were left out by choice.

## 9. Method

### The span

The first day shown is 2 April 2012, the first session of the financial year 2012-13. It is the first date from which everything the page shows exists: company prices, all nine sectors, India VIX and quarterly growth. Prices from September 2005 are still used, so that the depth below the 2008 peak and the violence of the first days are measured properly.

### How violent the market was

Let *r* be the logarithm of a day's close divided by the close before. Volatility is the square root of a weighted average of *r*², in which each day counts 0.94 times as much as the day after it:

```text
volatility(t) = √( Σ 0.94ᵏ · r(t−k)²  /  Σ 0.94ᵏ )      for k = 0, 1, 2, ...
```

This is an exponentially weighted moving average. The weight of 0.94 is the one J.P. Morgan's RiskMetrics made standard for daily data in the 1990s. Half of the total weight falls on the last 11 sessions or so. Volatility is given only after 20 moves, and it uses only that day and the days before it, so a new day never changes an old star's colour.

The colour ramp runs from a volatility of about 0.45% a day, at the red end, to about 5.5% a day, at the blue-white end, on a logarithmic scale.

### How far below the peak

```text
depth(t) = ln( close(t) / highest close up to t )
```

It is zero on a day that sets a new high, and negative on every other day. The scale is logarithmic. The text on the page turns it back into an ordinary percentage.

### How closely something moved with the market

ρ is the correlation between the daily returns of a sector or company and those of the NIFTY 500, over 60 sessions that end on the day itself. At least 48 of the 60 must exist. Correlation turns into distance by

```text
d = √( 2 · (1 − ρ) )
```

This is a common way to turn correlations into distances in the study of markets, in work that follows Mantegna (1999). Two things that move exactly together are at distance 0, two unrelated ones at 1.41, and two exact opposites at 2. The page draws `0.5 + 2d`, so that nothing sits inside the sun, and treats any correlation above 0.99 as 0.99.

### Which companies are shown

On each day, the 500 most traded ordinary shares on the NSE (series EQ and BE), ranked by their median daily turnover over the 60 sessions *before* that day.

This matters more than it seems to. Taking today's 500 largest companies and looking back would show only the survivors. Here a company that later collapsed, merged or was delisted is present for as long as it was among the most traded, and the choice never uses anything that was not known at the time. A company that did not trade that day, or lacks 48 usable returns, is not drawn, so the count is a little below 500.

### Splits, bonus issues and demergers

When a company splits its shares, the price drops and nobody has lost anything. The exchange's files are not corrected for this, and an uncorrected split looks like a terrible fall. So:

1. A return is always the close divided by the previous close *in the same file*. A missing day can therefore not create a false jump.
2. A day is left out for a company if its opening price, compared with the rest of the market, was more than 18.5% below the previous close.
3. It is also left out if the day's move, compared with the rest of the market, was larger than 20.5% and the open had already jumped by more than 13%. Most Indian shares cannot move more than 20% in a day.
4. Smaller cases are listed in [corporate_actions.csv](observatory/by_hand/corporate_actions.csv), taken from copies of the exchange's daily lists up to 24 December 2026. The program reads later ones from those lists itself.

Because each move is compared with the whole market's, a real crash is kept.

### Renames, funds and names

- **Renames.** A company that changes its symbol should stay one company. A new symbol is joined to an old one if its first "previous close" is exactly the old one's last close, within 10 sessions, or if both have the same ISIN, the international code of a share. A few cases that prices cannot show are listed by hand. A company appears under its present name on all its days.
- **Funds.** Exchange-traded funds trade next to shares and are not companies. They are recognised by their ISIN, then by their symbol, then by a short list.
- **Names.** They come from Wikipedia and from a list kept by hand. Where no name could be confirmed the page shows the exchange's code, because a code is better than a wrong name.

### Which days are shown

A day becomes a star only if all of these were recorded: the NIFTY 500, India VIX, all nine sectors and the company prices. The index and the sectors must also exist for the session before, because a move is measured from there. The rupee and the interest rate are published later, so the page holds their last value and says so.

Finding *missing* sessions takes more than a calendar, because India's market sometimes opens on a weekend or a holiday. Each daily file states every share's previous close. If those do not match the closes in the file before it, a session is missing between the two. The program then looks for it in the other copies, and afterwards the same test proves that the right day was found. If no copy has it, the day stays out.

### Inflation and growth

Both are changes over a year, in per cent, as the ministry publishes them. Both changed their base year, and are joined without any smoothing.

| | Older series | Newer series | Joined at |
|---|---|---|---|
| Consumer price inflation | Base 2012 | Base 2024 | January 2026 |
| Real GDP growth | Base 2011-12 | Base 2022-23 | October to December 2025 |

- For nine months (June to December 2013, and April and May 2020) no rate is given, so it is worked out from the ministry's own price index. The page says so.
- The ministry gives no release dates with its data. The dates used here are estimates, on the late side.
- The older series first appeared in February 2015. Figures for earlier periods were not known in that form at the time, and the page says that too.
- All values are the latest held. They can differ from what was first printed.

### The numbers behind the picture

For anyone who wants to check a position, or rebuild the picture. Units are the page's own.

| What | Formula |
|---|---|
| Star, across | (ln(volatility) + 4.55) × 1.25 − 0.18 |
| Star, up and down | 0.62 + depth × 1.45 |
| Star, near and far | Its place in the order of days, spread over 2.6 |
| Star and sun colour | (ln(volatility) + 5.4) ÷ 2.5, kept between 0 and 1 |
| Sun, planet and company height | Move × 3.2, where 1% is 0.01 |
| Planet and company distance | 0.5 + 2 × √(2 × (1 − ρ)) |
| Planet and company colour | 1 − e^(−size of move ÷ 6%) |
| Rupee ring height | (Today's rate ÷ that day's rate − 1) × 4.5, in rupees per dollar |
| Interest rate ring height | (That day's rate − today's rate) × 45, where 1 percentage point is 0.01 |
| Inflation and growth height | The yearly change × 5, where 1% is 0.01 |
| Inflation and growth colour | 1 − e^(−change from the figure before ÷ 4 percentage points) |

## 10. Known gaps and limits

**Seven trading sessions are left out**, all because no source has India VIX for them:

- 2012: 28 April, 8 September, 26 October and 13 November
- 2013: 11 May and 3 November
- 2014: 22 March

They are greyed out in the Finder with the reason. The newest session can join them for a few hours or days until all its data has arrived.

**The data**

- The sources are second-hand. Prices come from Yahoo and from volunteers' copies of the exchange's files, and any of these can be wrong, change or disappear. If one stops answering, the page goes on working with what you have.
- A small bonus issue or demerger that no list mentions would still show as a fall that never happened.
- The BIS can be two months behind, so newer decisions of the Reserve Bank are added by hand. Until somebody adds one, the ring shows the old rate. The next decision is due in early February 2027.
- Newly listed companies show their code until their name is added.
- Two copies downloaded at different times can differ slightly, because sources correct their history.

**The picture**

- Correlation over 60 sessions is a slow measure. A company that changed its habits last week still sits near its old place.
- It is a picture with three dimensions on a flat screen. What looks close may only be in front. Dragging the view helps.
- Colour carries meaning. Everything can also be read in words when you point at it, but the page has not been tested with colour-blind visitors or with screen readers.

**The program**

- See [what has been tried](#what-has-been-tried). Windows, macOS, Safari and touch screens have not.

## 11. What was tested statistically

A cloud of points always looks like something. Before the galaxy was built, a separate study asked whether its axes show anything about this market, or whether random numbers would draw the same picture.

**The test.** It used 5,221 days of the NIFTY 500, from 26 September 2005 to 18 December 2026. These were compared with 600 artificial histories, each put through the same calculation:

- 200 with the real daily returns in random order. They keep the size of the moves and lose their order.
- 200 made of random blocks of 20 real days. They keep what happens within a month and lose anything longer.
- 200 from GARCH(1,1) with fat tails, a standard model in which violent days follow violent days.

**What it found**

| Question | Real market | Artificial histories | Reading |
|---|---|---|---|
| Are violent days also deep days? Correlation of log volatility with depth | −0.65 | None of the 600 reached it. The middle values of the three kinds were −0.11, −0.22 and −0.12, and in the closest kind 95% were weaker than −0.37 | The link is real in this history, and none of the three models explains it. |
| How long does the market remember violence? Correlation of volatility with itself 120 sessions later | 0.41 | 0.05 for GARCH, in the middle | The memory lasts for months, longer than this model allows. |
| Largest fall from a peak | 64.3%, January 2008 to March 2009 | Within the range of GARCH | Not unusual for a market this violent. |
| Longest time below a peak | 1,558 sessions, to May 2014 | Within the range of GARCH | Not unusual either. |

This is why the galaxy uses volatility and depth. The first version of the project used the market's velocity, acceleration and "temperature". In the same study those axes looked almost the same for GARCH as for the real market, so they were dropped.

**What it does not show**

- **It says nothing about the future.** It describes how two measures of the same past go together.
- **The most important rival was not tested.** In an asymmetric GARCH model (GJR or EGARCH), falls raise volatility more than rises do. Such a model may well reproduce the link. That would explain it rather than remove it. Long-memory models (FIGARCH, HAR) were not tested either, nor any weight other than 0.94.
- **It is one history.** Twenty-one years hold only two or three great falls. Without 2008 and 2009 the correlation is −0.46, and from 2010 on it is −0.53. Those two were not compared with artificial histories, so they are hints.
- **The link is in the number more than in the picture.** A test that compared only the two-dimensional pictures could not tell the real one from GARCH.
- The study covers 2005 to 2026. The galaxy shows 2012 onwards.

The study was made on an earlier version of the project, and its script is not part of this repository. The definitions in [section 9](#9-method) and the description above are enough to repeat it.

## 12. How the code is organised

```text
run_observatory.py        the one program: sets up, updates, builds, opens
start-linux.sh            the same, with a click
start-mac.command
start-windows.bat

observatory/              Python: gets the data and builds the page
  sources/                one module for each source
    download.py           the shared downloader and its rules
    tables.py             how a source's figures are stored
    nifty_500.py          the index, from Yahoo
    yahoo_india.py        India VIX and the nine sectors, from Yahoo
    nse_archive.py        every company's daily prices
    nse_gaps.py           finds and fills missing sessions
    federal_reserve.py    the rupee
    ecb.py                the rupee's newest days
    bis.py                the policy rate
    mospi.py              inflation and growth
    company_names.py      names, from Wikipedia
  by_hand/                short lists for what no source says
  update.py               asks the sources that are out of date
  companies.py            the 500 companies of every day
  complete_days.py        which days were recorded in full
  slow_series.py          inflation and growth, with release dates
  market.py               volatility and depth
  names.py                how a company's name is written
  day_systems.py          packs what lies inside each day
  page.py                 writes observatory.html
  shared.py               the first day, the 60 sessions, safe writing

web/                      the page: HTML, CSS, JavaScript and one font
  scripts/
    data, state, colour                    what every other script reads
    galaxy, inside, system                 the stars; reading a day; the solar system
    shaders, system-shaders, gl, render    drawing
    camera, picking, controls, keys        moving and pointing
    labels, finder, guide                  words
    main                                   starts it, and draws each frame

tests/                    the tests
pictures/                 the three pictures in this document
data/                     made on your computer, never committed
observatory.html          made on your computer, never committed
```

### From source to screen

```text
  sources ──► data/external ──► companies.py, complete_days.py, slow_series.py ──► data/derived
                    │                                                                   │
                    └────────────► market.py, day_systems.py ◄──────────────────────────┘
                                              │
                               page.py  +  web/  ──►  observatory.html
```

1. `update.py` looks at when each source last answered, and asks those that are out of date, all at once. Prices are asked for again after 30 minutes, the newest rupee days after 6 hours, the other economic series after 20 hours and names after a week. Each source runs in a process of its own with a time limit, so one that hangs or fails cannot stop the others. `nse_gaps.py` runs last, because it looks for what the others lack.
2. The three steps in the middle turn raw files into the companies of each day, the list of complete days, and the slow series.
3. `page.py` puts the page's code, font and data into one file.

### What it is built with

- **Python**, with `numpy`, `pandas`, `yfinance` and `certifi`. Exact versions are in [requirements.txt](requirements.txt).
- **Plain JavaScript and WebGL 2**, with no framework, no graphics library and no build tools. Stars, gas, sun and rings are drawn by shaders written for this page.

### Decisions worth knowing about

- **One file.** The page can be opened with a double-click years from now, with no server and no connection. The price is 13 MB. The companies are stored as compact text inside the page and decoded one day at a time, so it still opens quickly.
- **What is drawn is what is picked.** The stars' positions live in one array that drawing, pointing, labels and the camera all read, so the ring can never be around a different star from the one you see.
- **Files appear whole or not at all.** What the program writes gets a temporary name first and its real name when it is complete, so stopping halfway leaves no broken files.
- **History only grows.** A stored price is not deleted because a source stops listing it. New rows from Yahoo must agree with the days already stored, which catches a ticker that has started to serve something else.
- **The same data gives the same result.** Renames and funds are worked out from the files or listed in the repository, and never typed in on one computer only.
- **Smooth before sharp.** If a computer cannot keep up, the gas is drawn more coarsely, and the stars stay sharp.

## 13. Tests

After the first run, from the project's folder:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
```

```bash
.venv/bin/python -m pytest
```

On Windows the first part is `.venv\Scripts\python.exe`.

There are 208 tests and they take about a minute and a half. They need Firefox, and none of them uses the network or your downloaded data. They cover how each source's files are read, how splits, renames, funds and missing sessions are handled, which days count as complete, what the program does when a source fails, and the page itself. For the page, a real Firefox opens it and points, scrolls, clicks and types, and the tests check what is on the screen.

## 14. Upkeep

Prices, indices, rates and names update themselves. Five short tables in [`observatory/by_hand/`](observatory/by_hand/) hold what no source says. They are plain CSV files, and [the note beside them](observatory/by_hand/__init__.py) says what each is for.

| Table | When it needs a new row |
|---|---|
| `rbi_decisions.csv` | After the Reserve Bank changes its rate, until the BIS has it. Write the date, the rate and the link to the press release. |
| `company_names.csv` | When a newly listed company shows as a code |
| `renames.csv` | When a company changes its symbol after a long pause in trading |
| `corporate_actions.csv` | If a bonus issue, rights issue or demerger still shows as a fall |
| `funds.csv` | If a fund appears among the companies |

Changes to the last four are used at the next start. For a new rate decision, start once with `--refetch`, because the BIS is otherwise asked only once in 20 hours.

## 15. Feedback and help

You are welcome here, whether or not you write code.

- **Tell what you thought.** What did you feel, what confused you, which day did you visit first? Write it in [Discussions](../../discussions).
- **Report a mistake.** If something breaks or a number looks wrong, open an [issue](../../issues). For wrong data, give the date, what the page showed, and a source for the right value. For a problem, give your system, your browser and the program's last lines.
- **Try it where it has not been tried.** A note that it worked, or did not, on Windows, a Mac, Safari or a phone's or tablet's screen is very useful.
- **Fix something.** Send a [pull request](../../pulls). Small ones are easiest to accept: a name, a rename, a rate decision, a bug. For anything larger, please start a discussion first. Run the tests, keep downloaded data out of it, and say why the change is right.

[seesawrides](https://github.com/seesawrides) decides what goes in.

## 16. How it was made

seesawrides had the idea, set the direction and judged the results. The code and this document were written with AI tools, under that direction. The work began in February 2026, and most of what you see was made in December 2026.

**It started as physics.** The first two versions treated the market as a moving body. Each day had a velocity (its return), an acceleration (the change in that return) and a temperature (its recent volatility), drawn as a drifting cloud in a plotting library. It was dark and calm and good to look at. It also had a weakness: two of the three axes were made from the same numbers. Velocity and acceleration are linked by arithmetic, so the cloud had the same tilt for any market, and for random numbers.

**Then came a test.** The study in [section 11](#11-what-was-tested-statistically) looked at four sets of axes and compared three of them with artificial markets. The original set showed almost nothing of its own. Volatility and depth below the peak showed a link that none of the artificial histories reached. So the old axes went, and time became the third.

**Then it became a sky.** With those axes the shape already looked like a galaxy, with a dense bank of quiet days and long arms of crisis. The plotting library was replaced by shaders written for this page. Colour was tied to violence alone, because red for down and green for up would have turned it back into a chart.

**Then the stars opened.** A star that only gave a date felt like a dead end. A solar system fitted what a day is: one market in the middle, and everything else held to it loosely or tightly. That gave distance its meaning, and it made a crash readable at a glance, because everything falls inwards.

**Then the record was made whole.** The first plan reached back to 2005, but sectors, companies and growth figures do not all go back that far, and some stars would have opened onto nothing. One complete record was chosen over a longer one with holes, and it starts in April 2012. At one point 135 sessions were still incomplete. Searching other copies filled all but two of them. The same search turned up special weekend and holiday sessions that nobody had listed, five of which lack India VIX. That makes the seven that are left out today.

**What was tried or considered, and left out**

- **Water as the setting, pulsing stars, and ripples or flares around great days.** The galaxy did not need them.
- **Sound, a flat background and a second set of colours.** The project keeps one consistent look.
- **The size of each day's surprise as an axis.** In the study it behaved almost like pure noise.
- **Inflation and growth as rings.** A ring has a place for every day, and these figures come by the month or the quarter. They became two far worlds with a dash for each figure.

**What may come next.** One idea is still waiting: *echoes*, where pointing at a day would light up the days in the past that were most like it.

## 17. Credits and licence

**Data.** Yahoo Finance. National Stock Exchange of India, through the third-party copies listed in [section 8](#8-where-the-data-comes-from-and-its-terms). Board of Governors of the Federal Reserve System, H.10. European Central Bank, euro foreign exchange reference rates, with rupees per dollar calculated by this project. Bank for International Settlements, central bank policy rates. Reserve Bank of India, press releases. Ministry of Statistics and Programme Implementation, Government of India. Company names from Wikipedia's contributors, CC BY-SA 4.0.

NIFTY, India VIX and all company names belong to their owners and are used here only to say what is shown.

**Methods.** J.P. Morgan and Reuters, *RiskMetrics Technical Document*, 1996, for the weight of 0.94. R. N. Mantegna, "Hierarchical structure in financial markets", *European Physical Journal B*, volume 11, 1999, which began the use of such distances, and G. Marti and others, ["A review of two decades of correlations, hierarchies, networks and clustering in financial markets"](https://arxiv.org/abs/1703.00485), for the form used here. T. Bollerslev, "Generalized autoregressive conditional heteroskedasticity", *Journal of Econometrics*, volume 31, 1986, for the GARCH model in the study.

**Font.** [Red Hat Display](https://github.com/RedHatOfficial/RedHatFont), by the Red Hat Project Authors, under the [SIL Open Font License 1.1](web/fonts/RedHatDisplay.LICENSE).

**Licence.** © 2026 seesawrides. All rights reserved. This is not open-source software, and [LICENSE](LICENSE) has the exact words. There are two exceptions. You may download the project and run it on your own computer to look at the Observatory. You may also copy and change the code as far as you need to prepare a pull request to this repository. Please do not reuse it in other work or post it anywhere else. The pictures are under the same notice. The font and the data keep their own terms.
