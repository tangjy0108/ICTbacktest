"""
Strategy 3 — Premium/Discount + OTE  [FULL ICT version]

Long  : EMA bullish bias  +  price in DISCOUNT  +  price in OTE zone (61.8–78.6 %)
        +  Bullish FVG OR Bullish OB exists within OTE zone (confluence)
Short : EMA bearish bias  +  price in PREMIUM   +  price in OTE zone
        +  Bearish FVG OR Bearish OB as confluence

Entry : current close (market order proxy)
SL    : below swing low (long) / above swing high (short), with 1 × ATR buffer
TP    : 2R
Max   : 1 trade per day
"""

from jesse.strategies import Strategy
from jesse import utils
import jesse.indicators as ta
import numpy as np
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from ict_helpers import (
    swing_low, swing_high,
    ote_long_zone, ote_short_zone,
    bullish_fvg, bearish_fvg,
    bullish_ob, bearish_ob,
    bias_bullish, bias_bearish,
    check_and_increment_daily,
)

RISK_PCT   = 2
MAX_DAY    = 1
EMA_PERIOD = 50
RANGE_N    = 50   # bars to define the current swing range


class OTE_ICT(Strategy):

    def _daily_ok(self) -> bool:
        ts = int(self.current_candle[0])
        from datetime import datetime, timezone
        today = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date()
        return not (self.vars.get('trade_date') == today and
                    self.vars.get('trade_count', 0) >= MAX_DAY)

    def _atr(self) -> float:
        v = ta.atr(self.candles, 14)
        return float(v) if v is not None and not np.isnan(v) else 0.0

    def _range(self):
        """Return (sl, sh) from the last RANGE_N completed candles."""
        sl = swing_low(self.candles,  RANGE_N)
        sh = swing_high(self.candles, RANGE_N)
        return sl, sh

    def _in_discount(self, sl, sh) -> bool:
        mid = (sl + sh) / 2.0
        return self.close < mid

    def _in_premium(self, sl, sh) -> bool:
        mid = (sl + sh) / 2.0
        return self.close > mid

    def _confluence_long(self, ote_lo, ote_hi) -> bool:
        """Is there a Bullish FVG or OB inside the OTE zone?"""
        fvg = bullish_fvg(self.candles)
        if fvg is not None:
            fvg_lo, fvg_hi, _ = fvg
            if fvg_hi >= ote_lo and fvg_lo <= ote_hi:
                return True
        ob = bullish_ob(self.candles)
        if ob is not None:
            ob_lo, ob_hi = ob
            if ob_hi >= ote_lo and ob_lo <= ote_hi:
                return True
        return False

    def _confluence_short(self, ote_lo, ote_hi) -> bool:
        fvg = bearish_fvg(self.candles)
        if fvg is not None:
            fvg_lo, fvg_hi, _ = fvg
            if fvg_hi >= ote_lo and fvg_lo <= ote_hi:
                return True
        ob = bearish_ob(self.candles)
        if ob is not None:
            ob_lo, ob_hi = ob
            if ob_hi >= ote_lo and ob_lo <= ote_hi:
                return True
        return False

    # ── entry signals ─────────────────────────────────────────────────────────

    def should_long(self) -> bool:
        if len(self.candles) < EMA_PERIOD + RANGE_N + 5:
            return False
        if self.is_open_position or not self._daily_ok():
            return False
        if not bias_bullish(self.candles, EMA_PERIOD):
            return False
        sl, sh = self._range()
        if sh - sl <= 0:
            return False
        if not self._in_discount(sl, sh):
            return False
        ote_lo, ote_hi = ote_long_zone(sl, sh)
        if not (ote_lo <= self.close <= ote_hi):
            return False
        return self._confluence_long(ote_lo, ote_hi)

    def should_short(self) -> bool:
        if len(self.candles) < EMA_PERIOD + RANGE_N + 5:
            return False
        if self.is_open_position or not self._daily_ok():
            return False
        if not bias_bearish(self.candles, EMA_PERIOD):
            return False
        sl, sh = self._range()
        if sh - sl <= 0:
            return False
        if not self._in_premium(sl, sh):
            return False
        ote_lo, ote_hi = ote_short_zone(sl, sh)
        if not (ote_lo <= self.close <= ote_hi):
            return False
        return self._confluence_short(ote_lo, ote_hi)

    def should_cancel_entry(self) -> bool:
        return True

    # ── order execution ───────────────────────────────────────────────────────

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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

    def update_position(self):
        pass
