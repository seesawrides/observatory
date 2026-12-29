"""
Observatory: India's market since April 2012, drawn as a galaxy of trading days.

  sources/           fetch the data and keep it in data/external
  by_hand/           short lists for what no source says
  update.py          asks the sources that are out of date, then rebuilds what follows
  companies.py       every company of every day
  complete_days.py   which days were recorded in full
  slow_series.py     inflation and economic growth
  market.py          how violent each day was, and how far below the peak
  day_systems.py     packs what lies inside each day
  page.py            writes observatory.html from web/ and all of the above
"""
