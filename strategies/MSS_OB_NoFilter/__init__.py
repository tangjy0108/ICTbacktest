"""
Strategy 2 — MSS + OB  [NO FILTER — baseline]

Simplified version: no EMA bias, no daily limit.
Uses only BOS (close above/below swing extreme) as the MSS proxy,
then enters OB retest — no sweep requirement.
Shows what MSS + OB looks like without the full ICT filter stack.
"""

from jesse.strategies import Strategy
from jesse import utils
import jesse.indicators as ta
import numpy as np
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from ict_helpers import swing_low, swing_high, bullish_ob, bearish_ob

RISK_PCT = 2
SWING_N  = 20


class MSS_OB_NoFilter(Strategy):

    def _atr(self) -> float:
        v = ta.atr(self.candles, 14)
        return float(v) if v is not None and not np.isnan(v) else 0.0

    def _bullish_bos(self) -> bool:
        """Price closed above recent swing high (simple BOS, no sweep required)."""
        if len(self.candles) < SWING_N + 5:
            return False
        sh = swing_high(self.candles[:-1], SWING_N)   # exclude current bar
        return self.close > sh

    def _bearish_bos(self) -> bool:
        if len(self.candles) < SWING_N + 5:
            return False
        sl = swing_low(self.candles[:-1], SWING_N)
        return self.close < sl

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 35 or self.is_open_position:
            return False
        if not self._bullish_bos():
            return False
        ob = bullish_ob(self.candles)
        if ob is None:
            return False
        ob_lo, ob_hi = ob
        return ob_lo <= self.close <= ob_hi

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 35 or self.is_open_position:
            return False
        if not self._bearish_bos():
            return False
        ob = bearish_ob(self.candles)
        if ob is None:
            return False
        ob_lo, ob_hi = ob
        return ob_lo <= self.close <= ob_hi

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        ob = bullish_ob(self.candles)
        if ob is None:
            return
        ob_lo, _ = ob
        atr   = self._atr()
        entry = self.close
        stop  = ob_lo - max(atr, ob_lo * 0.001)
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
        ob = bearish_ob(self.candles)
        if ob is None:
            return
        _, ob_hi = ob
        atr   = self._atr()
        entry = self.close
        stop  = ob_hi + max(atr, ob_hi * 0.001)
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
