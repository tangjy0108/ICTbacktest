"""
Strategy 2 — Market Structure Shift + Order Block Retest  [FULL ICT version]

Logic (long):
  1. EMA bullish bias
  2. Bullish MSS confirmed in last 40 bars  (SSL sweep → BOS above swing high)
  3. Price retraces into the Bullish Order Block (last bearish candle before BOS)
  4. Candle closes inside OB zone (not below OB low → no invalidation)

Short: mirror

Entry : market order at OB zone mid (limit at current close within OB)
SL    : 1 × ATR below OB low  (long) / above OB high (short)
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
    bullish_mss, bearish_mss,
    bullish_ob, bearish_ob,
    bias_bullish, bias_bearish,
    check_and_increment_daily,
)

RISK_PCT   = 2
MAX_DAY    = 1
EMA_PERIOD = 50


class MSS_OB_ICT(Strategy):

    def _daily_ok(self) -> bool:
        ts = int(self.current_candle[0])
        from datetime import datetime, timezone
        today = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date()
        return not (self.vars.get('trade_date') == today and
                    self.vars.get('trade_count', 0) >= MAX_DAY)

    def _atr(self) -> float:
        v = ta.atr(self.candles, 14)
        return float(v) if v is not None and not np.isnan(v) else 0.0

    # ── entry signals ─────────────────────────────────────────────────────────

    def should_long(self) -> bool:
        if len(self.candles) < EMA_PERIOD + 50:
            return False
        if self.is_open_position or not self._daily_ok():
            return False
        if not bias_bullish(self.candles, EMA_PERIOD):
            return False
        if not bullish_mss(self.candles, window=40):
            return False
        ob = bullish_ob(self.candles)
        if ob is None:
            return False
        ob_lo, ob_hi = ob
        # Price must be inside OB zone and not have broken below it
        return ob_lo <= self.close <= ob_hi

    def should_short(self) -> bool:
        if len(self.candles) < EMA_PERIOD + 50:
            return False
        if self.is_open_position or not self._daily_ok():
            return False
        if not bias_bearish(self.candles, EMA_PERIOD):
            return False
        if not bearish_mss(self.candles, window=40):
            return False
        ob = bearish_ob(self.candles)
        if ob is None:
            return False
        ob_lo, ob_hi = ob
        return ob_lo <= self.close <= ob_hi

    def should_cancel_entry(self) -> bool:
        return True

    # ── order execution ───────────────────────────────────────────────────────

    def go_long(self):
        ob = bullish_ob(self.candles)
        if ob is None:
            return
        ob_lo, ob_hi = ob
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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

    def go_short(self):
        ob = bearish_ob(self.candles)
        if ob is None:
            return
        ob_lo, ob_hi = ob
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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

    def update_position(self):
        pass
