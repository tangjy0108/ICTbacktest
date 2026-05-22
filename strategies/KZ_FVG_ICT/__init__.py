"""
Strategy 1 — Kill Zone + Fair Value Gap  [FULL ICT version]

Long  : London/NY Kill Zone  +  EMA bullish bias  +  SSL sweep  +  Bullish FVG
Short : London/NY Kill Zone  +  EMA bearish bias  +  BSL sweep  +  Bearish FVG

Entry : limit at FVG midpoint
SL    : beyond FVG boundary (low-1 tick for longs / high+1 tick for shorts)
TP    : 2R
Max   : 1 trade per day
"""

from jesse.strategies import Strategy
from jesse import utils
import numpy as np
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from ict_helpers import (
    in_killzone, bullish_sweep, bearish_sweep,
    bullish_fvg, bearish_fvg,
    bias_bullish, bias_bearish,
    check_and_increment_daily,
)

RISK_PCT      = 2
MAX_DAY       = 1
SWING_N       = 20
EMA_PERIOD    = 50


class KZ_FVG_ICT(Strategy):

    # ── helpers ──────────────────────────────────────────────────────────────

    def _ok_to_trade(self) -> bool:
        if self.is_open_position:
            return False
        ts = int(self.current_candle[0])
        if not in_killzone(ts):
            return False
        # peek (don't increment) to stay idempotent across should_long/short
        from datetime import datetime, timezone
        today = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date()
        if self.vars.get('trade_date') == today and \
           self.vars.get('trade_count', 0) >= MAX_DAY:
            return False
        return True

    # ── entry signals ─────────────────────────────────────────────────────────

    def should_long(self) -> bool:
        if len(self.candles) < EMA_PERIOD + 30:
            return False
        if not self._ok_to_trade():
            return False
        if not bias_bullish(self.candles, EMA_PERIOD):
            return False
        if not bullish_sweep(self.candles, SWING_N):
            return False
        fvg = bullish_fvg(self.candles)
        if fvg is None:
            return False
        lo, hi, _ = fvg
        return lo <= self.close <= hi * 1.002

    def should_short(self) -> bool:
        if len(self.candles) < EMA_PERIOD + 30:
            return False
        if not self._ok_to_trade():
            return False
        if not bias_bearish(self.candles, EMA_PERIOD):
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

    # ── order execution ───────────────────────────────────────────────────────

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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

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
        check_and_increment_daily(self.vars, int(self.current_candle[0]), MAX_DAY)

    def update_position(self):
        pass
