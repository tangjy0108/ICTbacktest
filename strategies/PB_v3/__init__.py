"""
PB_v3 — Deep Pullback + ATR Zone + FVG/OB Confluence (full ICT)
================================================================
Question this tests: does requiring a structural reason (FVG or OB) at the
pullback zone further improve over just the ATR zone?

Adds to PB_v2:
  + Inside the ATR zone, there must also be a Bullish FVG (min size filtered)
    OR a Bullish OB (last bearish candle before recent up-move)
  This tests whether "structural confluence" at the pullback point adds edge.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
from ict_helpers import swing_low, swing_high, safe_atr, SLIP, \
                        bias_bull, bias_bear, \
                        atr_zone_long, atr_zone_short, \
                        bullish_fvg_min, bearish_fvg_min, \
                        bullish_ob, bearish_ob

RISK_PCT = 2
SWING_N  = 20
EMA_PER  = 50


class PB_v3(Strategy):

    def _confluence_long(self, z_lo, z_hi) -> bool:
        """FVG or OB overlapping the ATR zone."""
        fvg = bullish_fvg_min(self.candles)
        if fvg is not None:
            flo, fhi, _ = fvg
            if fhi >= z_lo and flo <= z_hi:
                return True
        ob = bullish_ob(self.candles)
        if ob is not None:
            olo, ohi = ob
            if ohi >= z_lo and olo <= z_hi:
                return True
        return False

    def _confluence_short(self, z_lo, z_hi) -> bool:
        fvg = bearish_fvg_min(self.candles)
        if fvg is not None:
            flo, fhi, _ = fvg
            if fhi >= z_lo and flo <= z_hi:
                return True
        ob = bearish_ob(self.candles)
        if ob is not None:
            olo, ohi = ob
            if ohi >= z_lo and olo <= z_hi:
                return True
        return False

    def should_long(self) -> bool:
        if len(self.candles) < EMA_PER + 35 or self.is_open_position:
            return False
        if not bias_bull(self.candles, EMA_PER):
            return False
        zone = atr_zone_long(self.candles, atr_mult_lo=0.25, atr_mult_hi=1.5, swing_n=SWING_N)
        if zone is None:
            return False
        z_lo, z_hi = zone
        if not (z_lo <= self.close <= z_hi):
            return False
        return self._confluence_long(z_lo, z_hi)

    def should_short(self) -> bool:
        if len(self.candles) < EMA_PER + 35 or self.is_open_position:
            return False
        if not bias_bear(self.candles, EMA_PER):
            return False
        zone = atr_zone_short(self.candles, atr_mult_lo=0.25, atr_mult_hi=1.5, swing_n=SWING_N)
        if zone is None:
            return False
        z_lo, z_hi = zone
        if not (z_lo <= self.close <= z_hi):
            return False
        return self._confluence_short(z_lo, z_hi)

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
