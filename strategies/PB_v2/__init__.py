"""
PB_v2 — Deep Pullback + ATR Zone (replaces Fibonacci OTE)
==========================================================
Question this tests: does narrowing entry to a specific ATR zone near the
swing extreme improve over any below-EMA pullback?

Adds to PB_v1:
  + Price must be within the ATR zone:
      [swing_low + 0.25*ATR,  swing_low + 1.5*ATR]  (for longs)
    → too close to SL is filtered out (< 0.25×ATR buffer)
    → too shallow a pullback is filtered out (> 1.5×ATR from swing)
    This is a quantifiable, ATR-based substitute for the Fib 61.8-78.6% OTE.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_low, swing_high, safe_atr, SLIP, \
                        bias_bull, bias_bear, atr_zone_long, atr_zone_short

RISK_PCT = 2
SWING_N  = 20
EMA_PER  = 50


class PB_v2(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < EMA_PER + 30 or self.is_open_position:
            return False
        if not bias_bull(self.candles, EMA_PER):
            return False
        zone = atr_zone_long(self.candles, atr_mult_lo=0.25, atr_mult_hi=1.5, swing_n=SWING_N)
        if zone is None:
            return False
        z_lo, z_hi = zone
        return z_lo <= self.close <= z_hi

    def should_short(self) -> bool:
        if len(self.candles) < EMA_PER + 30 or self.is_open_position:
            return False
        if not bias_bear(self.candles, EMA_PER):
            return False
        zone = atr_zone_short(self.candles, atr_mult_lo=0.25, atr_mult_hi=1.5, swing_n=SWING_N)
        if zone is None:
            return False
        z_lo, z_hi = zone
        return z_lo <= self.close <= z_hi

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        atr  = safe_atr(self.candles)
        if atr == 0:
            return
        sl   = swing_low(self.candles, SWING_N)
        entry = self.price * (1 + SLIP)
        stop  = sl - atr
        if entry <= stop or stop <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, entry + 2.0 * (entry - stop)

    def go_short(self):
        atr  = safe_atr(self.candles)
        if atr == 0:
            return
        sh    = swing_high(self.candles, SWING_N)
        entry = self.price * (1 - SLIP)
        stop  = sh + atr
        tp    = entry - 2.0 * (stop - entry)
        if tp <= 0 or stop <= entry:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.sell        = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, tp

    def update_position(self):
        pass
