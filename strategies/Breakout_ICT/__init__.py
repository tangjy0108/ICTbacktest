from jesse.strategies import Strategy
import jesse.indicators as ta
from jesse import utils
import numpy as np


class Breakout_ICT(Strategy):
    """
    Strategy 1: Breakout + Liquidity Sweep  [WITH ICT Filter]

    Entry:
      Core   : close > highest high of previous 20 candles (breakout)
      ICT    : current low < lowest low of previous 10 candles (sweep)
               AND close > that low (price swept down then recovered)

    Risk:
      SL  : lowest low of the 10-candle sweep zone
      TP  : 2R  (entry + 2 * (entry - SL))
    """

    LOOKBACK_BREAKOUT = 20
    LOOKBACK_SWEEP    = 10
    RISK_PCT          = 2   # % of available margin to risk per trade

    def should_long(self) -> bool:
        if len(self.candles) < self.LOOKBACK_BREAKOUT + 2:
            return False

        # Core: close > highest high of previous LOOKBACK_BREAKOUT candles
        prev_highs  = self.candles[-(self.LOOKBACK_BREAKOUT + 1):-1, 3]
        if not (self.close > np.max(prev_highs)):
            return False

        # ICT filter: liquidity sweep below previous LOOKBACK_SWEEP lows
        prev_lows   = self.candles[-(self.LOOKBACK_SWEEP + 1):-1, 4]
        sweep_level = np.min(prev_lows)
        swept       = self.candles[-1, 4] < sweep_level   # wick went below
        recovered   = self.close > sweep_level              # closed back above

        return swept and recovered

    def should_short(self) -> bool:
        return False

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        entry = self.price

        prev_lows = self.candles[-(self.LOOKBACK_SWEEP + 1):-1, 4]
        stop      = np.min(prev_lows)

        if entry <= stop or stop <= 0:
            return

        take_profit = entry + 2.0 * (entry - stop)

        qty = utils.risk_to_qty(
            self.available_margin,
            self.RISK_PCT,
            entry,
            stop,
            self.fee_rate,
        )
        if qty <= 0:
            return

        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, take_profit

    def go_short(self):
        pass

    def update_position(self):
        pass
