"""
SC_v3 — Structure Continuation + OB + MSS (full ICT)
=====================================================
Question this tests: does requiring a SWEEP before the BOS (= Market
Structure Shift) further improve the OB retest trade?

Adds to SC_v2:
  + Before the BOS bar there must have been a liquidity sweep
    (SSL sweep for longs: wick below swing low + close above)
    This upgrades a plain BOS to a full MSS.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_low, swing_high, safe_atr, SLIP, \
                        detect_bos_pullback_long, detect_bos_pullback_short, \
                        bullish_ob, bearish_ob, recent_sweep_bull, recent_sweep_bear

RISK_PCT = 2
SWING_N  = 20


class SC_v3(Strategy):

    def _mss_long(self):
        """Returns (found, bos_ago, ob) if full MSS confirmed."""
        found, bos_ago, _ = detect_bos_pullback_long(
            self.candles, bos_lookback=8, swing_n=SWING_N)
        if not found or bos_ago < 3:
            return False, -1, None
        # Check sweep existed BEFORE the BOS bar
        pre_bos = self.candles[:-(bos_ago - 1)]
        sweep_ok, _ = recent_sweep_bull(pre_bos, min_ago=1, max_ago=15, swing_n=SWING_N)
        if not sweep_ok:
            return False, -1, None
        ob = bullish_ob(self.candles[:-(bos_ago - 1)])
        if ob is None:
            return False, -1, None
        return True, bos_ago, ob

    def _mss_short(self):
        found, bos_ago, _ = detect_bos_pullback_short(
            self.candles, bos_lookback=8, swing_n=SWING_N)
        if not found or bos_ago < 3:
            return False, -1, None
        pre_bos = self.candles[:-(bos_ago - 1)]
        sweep_ok, _ = recent_sweep_bear(pre_bos, min_ago=1, max_ago=15, swing_n=SWING_N)
        if not sweep_ok:
            return False, -1, None
        ob = bearish_ob(self.candles[:-(bos_ago - 1)])
        if ob is None:
            return False, -1, None
        return True, bos_ago, ob

    def should_long(self) -> bool:
        if len(self.candles) < SWING_N + 25 or self.is_open_position:
            return False
        valid, _, ob = self._mss_long()
        if not valid or ob is None:
            return False
        return ob[0] <= self.close <= ob[1]

    def should_short(self) -> bool:
        if len(self.candles) < SWING_N + 25 or self.is_open_position:
            return False
        valid, _, ob = self._mss_short()
        if not valid or ob is None:
            return False
        return ob[0] <= self.close <= ob[1]

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        valid, _, ob = self._mss_long()
        if not valid or ob is None:
            return
        atr   = safe_atr(self.candles)
        entry = self.price * (1 + SLIP)
        stop  = ob[0] - max(atr, ob[0] * 0.001)
        if entry <= stop or stop <= 0:
            return
        qty = utils.risk_to_qty(self.available_margin, RISK_PCT, entry, stop, self.fee_rate)
        if qty <= 0:
            return
        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, entry + 2.0 * (entry - stop)

    def go_short(self):
        valid, _, ob = self._mss_short()
        if not valid or ob is None:
            return
        atr   = safe_atr(self.candles)
        entry = self.price * (1 - SLIP)
        stop  = ob[1] + max(atr, ob[1] * 0.001)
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
