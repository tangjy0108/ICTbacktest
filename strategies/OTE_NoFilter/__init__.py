"""
Strategy 3 — OTE  [NO FILTER — baseline]

Minimal version: no bias, no confluence, no daily limit.
Entry purely when price is inside the OTE zone (61.8–78.6 % retracement).
Baseline comparison: does ICT confluence filter actually improve the OTE concept?
"""

from jesse.strategies import Strategy
from jesse import utils
import jesse.indicators as ta
import numpy as np
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from ict_helpers import swing_low, swing_high, ote_long_zone, ote_short_zone

RISK_PCT = 2
RANGE_N  = 50


class OTE_NoFilter(Strategy):

    def _atr(self) -> float:
        v = ta.atr(self.candles, 14)
        return float(v) if v is not None and not np.isnan(v) else 0.0

    def _range(self):
        return swing_low(self.candles, RANGE_N), swing_high(self.candles, RANGE_N)

    def should_long(self) -> bool:
        if len(self.candles) < RANGE_N + 10 or self.is_open_position:
            return False
        sl, sh = self._range()
        if sh - sl <= 0:
            return False
        ote_lo, ote_hi = ote_long_zone(sl, sh)
        return ote_lo <= self.close <= ote_hi

    def should_short(self) -> bool:
        if len(self.candles) < RANGE_N + 10 or self.is_open_position:
            return False
        sl, sh = self._range()
        if sh - sl <= 0:
            return False
        ote_lo, ote_hi = ote_short_zone(sl, sh)
        return ote_lo <= self.close <= ote_hi

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        sl, sh = self._range()
        atr    = self._atr()
        entry  = self.close
        stop   = sl - max(atr, sl * 0.001)
        if entry <= stop or stop <= 0:
            return
        tp  = entry + 2.0 * (entry - stop)
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, tp

    def go_short(self):
        sl, sh = self._range()
        atr    = self._atr()
        entry  = self.close
        stop   = sh + max(atr, sh * 0.001)
        if stop <= entry or entry <= 0:
            return
        tp  = entry - 2.0 * (stop - entry)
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
