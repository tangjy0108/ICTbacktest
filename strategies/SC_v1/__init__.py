"""
SC_v1 — Structure Continuation baseline
========================================
Question this tests: does entering ANY pullback after a BOS have edge?

Long : BOS confirmed (a bar 2-8 bars ago closed > 20-bar swing high)
       + current close < that BOS bar's close (price has pulled back)
Short: mirror
SL   : recent swing low/high ± 1×ATR
TP   : 2R

No OB requirement, no sweep requirement — pure BOS + any pullback.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_low, swing_high, safe_atr, SLIP, \
                        detect_bos_pullback_long, detect_bos_pullback_short

RISK_PCT = 2
SWING_N  = 20


class SC_v1(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 15 or self.is_open_position:
            return False
        found, _, _ = detect_bos_pullback_long(self.candles, bos_lookback=8, swing_n=SWING_N)
        return found

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 15 or self.is_open_position:
            return False
        found, _, _ = detect_bos_pullback_short(self.candles, bos_lookback=8, swing_n=SWING_N)
        return found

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
