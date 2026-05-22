"""
BO_v3 — Breakout + Sweep + Kill Zone
=====================================
Question this tests: does restricting to London/NY Kill Zone further improve edge?

Adds to BO_v2:
  + Current bar must be inside London KZ (08–11 UTC) or NY KZ (13:30–16 UTC)
  + Max 1 trade per day (kill zone naturally limits frequency)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_high, swing_low, safe_atr, SLIP, \
                        recent_sweep_bull, recent_sweep_bear, \
                        in_killzone, daily_under_limit, daily_trade_allowed

RISK_PCT    = 2
SWING_N     = 20
MAX_PER_DAY = 1


class BO_v3(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 15 or self.is_open_position:
            return False
        ts = int(self.current_candle[0])
        if not in_killzone(ts):
            return False
        if not daily_under_limit(self.vars, ts, MAX_PER_DAY):
            return False
        if self.close <= swing_high(self.candles, SWING_N):
            return False
        found, _ = recent_sweep_bull(self.candles, min_ago=1, max_ago=10, swing_n=SWING_N)
        return found

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 15 or self.is_open_position:
            return False
        ts = int(self.current_candle[0])
        if not in_killzone(ts):
            return False
        if not daily_under_limit(self.vars, ts, MAX_PER_DAY):
            return False
        if self.close >= swing_low(self.candles, SWING_N):
            return False
        found, _ = recent_sweep_bear(self.candles, min_ago=1, max_ago=10, swing_n=SWING_N)
        return found

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        atr = safe_atr(self.candles)
        if atr == 0:
            return
        ts    = int(self.current_candle[0])
        entry = self.price * (1 + SLIP)
        stop  = entry - 2.0 * atr
        if stop <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        if not daily_trade_allowed(self.vars, ts, MAX_PER_DAY):
            return
        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, entry + 2.0 * (entry - stop)

    def go_short(self):
        atr = safe_atr(self.candles)
        if atr == 0:
            return
        ts    = int(self.current_candle[0])
        entry = self.price * (1 - SLIP)
        stop  = entry + 2.0 * atr
        tp    = entry - 2.0 * (stop - entry)
        if tp <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        if not daily_trade_allowed(self.vars, ts, MAX_PER_DAY):
            return
        self.sell        = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, tp

    def update_position(self):
        pass
