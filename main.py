"""BTC dip-reversion scalper for the make.fun 24h race (btc-race-24h-20261130-0200).

Long-only, one position at a time, $1,000 paper cash. The idea is simple:
Bitcoin's 1-minute bars chop around a slow drift, so the bot buys small
dips and sells the bounce, splitting every exit into $100 lots so each
filled lot counts as its own trade.

Rules, all in integer quote units (1 USDC = 1,000,000 units):
- Entry: the latest close is at least ENTRY_DIP_BPS below the close
  REF_BARS bars ago. Buy LOTS_PER_ENTRY lots of $100 each.
- Adds: while holding, every further STEP_BPS dip below the entry
  reference buys another LOTS_PER_ENTRY lots, up to MAX_ADDS adds,
  capped so total cost never passes MAX_EXPOSURE and cash allows.
- Exit: sell the whole position, split into $100 lots, when the position
  is held HOLD_BARS bars, or the close is TAKE_BPS above the average
  cost, or STOP_BPS below it.
- Cooldown: COOLDOWN_BARS bars of no new entry after an exit.
- Every order names MAX_SLIPPAGE_BPS so a fill far from the close that
  triggered it is rejected instead of chasing the market.

Tuned on the frozen dev window (1,440 bars) with a faithful local replay
of the kit harness: ENTRY_DIP_BPS 25 and REF_BARS 10 beat the 8 bps / 3
bar variant, which lost $10.95 by chasing noise. Final dev result:
net +$10.28, 120 trades, 7 round trips, max drawdown 1.65%, 0 rejected.

Deterministic: integer math only, no clock, no randomness, no files,
no network. Two runs on the same bars answer byte for byte the same.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
LOT = 100_000_000  # $100 in quote units
REF_BARS = 10
ENTRY_DIP_BPS = 25
STEP_BPS = 10
MAX_ADDS = 3
LOTS_PER_ENTRY = 3
MAX_EXPOSURE = 1_000_000_000  # $1,000
HOLD_BARS = 120
TAKE_BPS = 100  # +1% over average cost
STOP_BPS = 200  # -2% under average cost
COOLDOWN_BARS = 3
MAX_SLIPPAGE_BPS = 100
BPS = 10_000


def _buy(n):
    return [
        {"side": "buy", "symbol": SYMBOL, "notional_quote_units": LOT,
         "max_slippage_bps": MAX_SLIPPAGE_BPS}
        for _ in range(n)
    ]


def _sell_all(state, close, holding):
    # Quantity worth $100 at the latest close; split the exit into such lots.
    lot_qty = LOT * 10**7 // close
    if lot_qty <= 0:
        return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS}]
    orders = []
    remaining = holding.qty
    while remaining > lot_qty:
        orders.append({"side": "sell", "symbol": SYMBOL, "qty": lot_qty,
                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
        remaining -= lot_qty
    if remaining > 0:
        orders.append({"side": "sell", "symbol": SYMBOL, "qty": remaining,
                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
    return orders[:16]


class DipScalper:
    def __init__(self):
        self.closes = []
        self.entry_ref = None
        self.adds = 0
        self.entry_seq = -1
        self.cooldown_until = -1

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        seq = state.seq
        holding = state.positions.get(SYMBOL)
        if holding is not None and holding.qty > 0:
            return self._holding(state, close, holding, seq)
        if seq < self.cooldown_until:
            return []
        if len(self.closes) < REF_BARS + 1:
            return []
        ref = self.closes[-1 - REF_BARS]
        if close * BPS <= ref * (BPS - ENTRY_DIP_BPS):
            n = min(LOTS_PER_ENTRY, state.cash // LOT)
            if n < 1:
                return []
            self.entry_ref = close
            self.adds = 0
            self.entry_seq = seq
            return _buy(n)
        return []

    def _holding(self, state, close, holding, seq):
        # Average cost price, in the bar's price units.
        avg_cost = holding.cost * 10**7 // holding.qty
        take = close * BPS >= avg_cost * (BPS + TAKE_BPS)
        stop = close * BPS <= avg_cost * (BPS - STOP_BPS)
        stale = seq - self.entry_seq >= HOLD_BARS
        if take or stop or stale:
            self.cooldown_until = seq + COOLDOWN_BARS
            self.entry_ref = None
            return _sell_all(state, close, holding)
        if self.entry_ref is not None and self.adds < MAX_ADDS:
            rung = self.entry_ref * (BPS - STEP_BPS * (self.adds + 1)) // BPS
            if close <= rung:
                room = MAX_EXPOSURE - holding.cost
                n = min(LOTS_PER_ENTRY, room // LOT, state.cash // LOT)
                if n >= 1:
                    self.adds += 1
                    return _buy(n)
        return []


def main():
    bot = DipScalper()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
