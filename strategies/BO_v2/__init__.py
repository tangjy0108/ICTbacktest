"""
BO_v2 — Breakout + Liquidity Sweep (temporally separated)
=========================================================
Question this tests: does requiring a sweep BEFORE breakout improve edge?

Adds to BO_v1:
  + A bullish/bearish sweep must have occurred 1–10 bars BEFORE the
    current breakout bar (temporal separation — sweep is confirmed history).

Temporal fix vs old code:
  Old: sweep and breakout could be same candle → unrealistic fill
  New: sweep confirmed ≥ 1 bar before current → realistic entry
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_high, swing_low, safe_atr, SLIP, \
                        recent_sweep_bull, recent_sweep_bear

RISK_PCT = 2
SWING_N  = 20


class BO_v2(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 15 or self.is_open_position:
            return False
        if self.close <= swing_high(self.candles, SWING_N):
            return False
        found, _ = recent_sweep_bull(self.candles, min_ago=1, max_ago=10, swing_n=SWING_N)
        return found

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 15 or self.is_open_position:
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
        entry = self.price * (1 + SLIP)
        stop  = entry - 2.0 * atr
        if stop <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, entry + 2.0 * (entry - stop)

    def go_short(self):
        atr = safe_atr(self.candles)
        if atr == 0:
            return
        entry = self.price * (1 - SLIP)
        stop  = entry + 2.0 * atr
        tp    = entry - 2.0 * (stop - entry)
        if tp <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.sell        = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, tp

    def update_position(self):
        pass
