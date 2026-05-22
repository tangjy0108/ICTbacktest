"""
SC_v2 — Structure Continuation + Order Block retest
=====================================================
Question this tests: does entering AT the OB (origin of the move) improve
over entering at any arbitrary pullback level?

Adds to SC_v1:
  + Price must be inside the Order Block zone when we enter
    (OB = last opposite-direction candle before the BOS bar)
  + SL tightened to just below OB low (structural invalidation)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_low, swing_high, safe_atr, SLIP, \
                        detect_bos_pullback_long, detect_bos_pullback_short, \
                        bullish_ob, bearish_ob

RISK_PCT = 2
SWING_N  = 20


class SC_v2(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 20 or self.is_open_position:
            return False
        found, bos_ago, _ = detect_bos_pullback_long(
            self.candles, bos_lookback=8, swing_n=SWING_N)
        if not found:
            return False
        # OB is identified from candles BEFORE the BOS bar
        ob = bullish_ob(self.candles[:-(bos_ago - 1)] if bos_ago > 1 else self.candles)
        if ob is None:
            return False
        ob_lo, ob_hi = ob
        return ob_lo <= self.close <= ob_hi

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 20 or self.is_open_position:
            return False
        found, bos_ago, _ = detect_bos_pullback_short(
            self.candles, bos_lookback=8, swing_n=SWING_N)
        if not found:
            return False
        ob = bearish_ob(self.candles[:-(bos_ago - 1)] if bos_ago > 1 else self.candles)
        if ob is None:
            return False
        ob_lo, ob_hi = ob
        return ob_lo <= self.close <= ob_hi

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        found, bos_ago, _ = detect_bos_pullback_long(self.candles, bos_lookback=8, swing_n=SWING_N)
        if not found:
            return
        ob = bullish_ob(self.candles[:-(bos_ago - 1)] if bos_ago > 1 else self.candles)
        if ob is None:
            return
        ob_lo, _ = ob
        atr   = safe_atr(self.candles)
        entry = self.price * (1 + SLIP)
        stop  = ob_lo - max(atr, ob_lo * 0.001)
        if entry <= stop or stop <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, entry + 2.0 * (entry - stop)

    def go_short(self):
        found, bos_ago, _ = detect_bos_pullback_short(self.candles, bos_lookback=8, swing_n=SWING_N)
        if not found:
            return
        ob = bearish_ob(self.candles[:-(bos_ago - 1)] if bos_ago > 1 else self.candles)
        if ob is None:
            return
        _, ob_hi = ob
        atr   = safe_atr(self.candles)
        entry = self.price * (1 - SLIP)
        stop  = ob_hi + max(atr, ob_hi * 0.001)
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
