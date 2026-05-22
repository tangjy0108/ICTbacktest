"""
PB_v1 — Deep Pullback baseline
================================
Question this tests: does buying oversold pullbacks in an uptrend have edge?

Long : EMA(50) sloping up  +  close < EMA(50)  +  close > 20-bar swing low
Short: EMA(50) sloping down + close > EMA(50)  +  close < 20-bar swing high
SL   : swing extreme ± 1×ATR
TP   : 2R

No ATR zone, no FVG/OB — just "in trend, price below EMA".
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import jesse.indicators as ta
import numpy as np
from ict_helpers import swing_low, swing_high, safe_atr, SLIP, bias_bull, bias_bear

RISK_PCT = 2
SWING_N  = 20
EMA_PER  = 50


class PB_v1(Strategy):

    def _ema50(self):
        v = ta.ema(self.candles, EMA_PER)
        return float(v) if v is not None and not np.isnan(float(v)) else None

    def should_long(self) -> bool:
        if len(self.candles) < EMA_PER + 30 or self.is_open_position:
            return False
        if not bias_bull(self.candles, EMA_PER):
            return False
        ema = self._ema50()
        if ema is None:
            return False
        sl = swing_low(self.candles, SWING_N)
        return self.close < ema and self.close > sl

    def should_short(self) -> bool:
        if len(self.candles) < EMA_PER + 30 or self.is_open_position:
            return False
        if not bias_bear(self.candles, EMA_PER):
            return False
        ema = self._ema50()
        if ema is None:
            return False
        sh = swing_high(self.candles, SWING_N)
        return self.close > ema and self.close < sh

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
