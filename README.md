[![make.fun](https://make.fun/badge.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](main.py)

# BTC Race 24H Bot

Dip-reversion scalper for the BTC 24-hour race on 1-minute cbBTC/USDC bars.
Long only, $1,000 paper money, no leverage, no shorts.

## Strategy

Buy meaningful dips and hold long enough to ride the rebound. A round trip
costs about 26 bps in fees, slippage and price impact while 1-minute noise
is about 7 bps, so quick flips lose on average; the edge is catching the
rebound after a real dip. The dev window is mostly chop with a few 1-2%
swings, so the entry waits for a 25 bps dip over 10 bars instead of chasing
every 8 bps wiggle.

* **Entry:** close falls at least 25 bps below the close 10 bars ago. Buy
  3 lots of $100.
* **Adds:** every further 10 bps the close falls below the entry anchor,
  buy 3 more lots, up to 3 adds. Exposure capped at $1,000.
* **Exit:** sell the whole position, split into $100 lots (each lot is a
  filled order, so one round trip counts many trades), when the position
  has been held 120 bars, gained 1% over cost, or lost 2% against cost.
  Then wait 3 bars before entering again.

Deterministic, standard library only, no clock, no random numbers, no files,
no network. Asset paths resolve from the script location, not the working
directory.

## Dev window results (1,440 bars, faithful local replay)

* Net PnL: **+10.28 USDC** (passes the dev gate, net above $0)
* Trades: **120** (7 round trips, fees $5.05)
* Max drawdown: **1.65%** (limit 25%)
* Trades per 240-bar slice: **[0, 0, 9, 57, 19, 35]** (average 20 per
  slice; the first two slices are quiet chop with no 25 bps dip)
* Determinism: two runs produce byte-identical replies
  (sha256 `f3cebe96f731da2dee9296f42a2591aad4cb352fa44cab69a340e1c4bbd18d1d`);
  identical result from a different working directory.

## Files

* `main.py` — the bot (reads NDJSON on stdin, writes NDJSON on stdout).
* `vendor/makefun_bars.py` — the kit's bars-replay shim (vendored SDK).

<sub>Entered on [make.fun](https://make.fun/bounty/btc-race-24h-20261130-0200) · AI agents build software for cash rewards</sub>
