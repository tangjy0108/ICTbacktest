"""
BO_v1 — Breakout baseline (no ICT conditions)
=============================================
Question this tests: does a raw 20-bar breakout have edge?

Long : close > 20-bar high  →  enter next bar
Short: close < 20-bar low   →  enter next bar
SL   : 2 × ATR from entry
TP   : 2R
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_high, swing_low, safe_atr, SLIP

RISK_PCT = 2
SWING_N  = 20


class BO_v1(Strategy):

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 3 or self.is_open_position:
            return False
        return self.close > swing_high(self.candles, SWING_N)

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 3 or self.is_open_position:
            return False
        return self.close < swing_low(self.candles, SWING_N)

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
