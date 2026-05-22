"""
Strategy 1 — Kill Zone + FVG  [NO FILTER — baseline]

Same sweep + FVG logic, but:
  × No session filter (trades 24/7)
  × No EMA bias filter
  × No daily trade limit
Allows direct comparison: does the Kill Zone filter add edge?
"""

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from ict_helpers import bullish_sweep, bearish_sweep, bullish_fvg, bearish_fvg

RISK_PCT = 2
SWING_N  = 20


class KZ_FVG_NoFilter(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < 35 or self.is_open_position:
            return False
        if not bullish_sweep(self.candles, SWING_N):
            return False
        fvg = bullish_fvg(self.candles)
        if fvg is None:
            return False
        lo, hi, _ = fvg
        return lo <= self.close <= hi * 1.002

    def should_short(self) -> bool:
        if len(self.candles) < 35 or self.is_open_position:
            return False
        if not bearish_sweep(self.candles, SWING_N):
            return False
        fvg = bearish_fvg(self.candles)
        if fvg is None:
            return False
        lo, hi, _ = fvg
        return lo * 0.998 <= self.close <= hi

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        fvg = bullish_fvg(self.candles)
        if fvg is None:
            return
        lo, hi, mid = fvg
        entry = mid
        stop  = lo * 0.9995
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
        fvg = bearish_fvg(self.candles)
        if fvg is None:
            return
        lo, hi, mid = fvg
        entry = mid
        stop  = hi * 1.0005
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
